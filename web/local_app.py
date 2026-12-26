"""FastAPI entry point for the independent local evidence viewer."""
import hmac
import json
import secrets
import time
from collections import deque
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from typing import Literal

from analysis_contract import ContractError, bound_project, project, suggested, validate_output
from model_clients import (DEEPSEEK_BASE, MODEL_NAME, CompatibleChatClient, MockClient,
                           ModelFailure, credential_for, normalize_url, real_ready, request_messages)
from model_storage import DemoState, key_valid
from task_registry import Registry, RegistryError
from task_snapshot import parse_strict_json
from contract_review import ContractReviewError, MAX_REQUEST as CONTRACT_REVIEW_MAX_REQUEST, review_contract
from contract_workbench import ContractWorkbench, MAX_ARCHIVE_REQUEST
import hashlib

ROOT = Path(__file__).resolve().parent
MAX_BODY = 1024 * 1024


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    mode: Literal["mock", "real"] = "mock"
    provider: Literal["deepseek", "compatible"] = "deepseek"
    base_url: str = Field(default=DEEPSEEK_BASE, max_length=360)
    model_name: str = Field(default="", max_length=80)
    timeout_seconds: int = Field(default=30, ge=3, le=120)
    max_output_tokens: int = Field(default=600, ge=128, le=2048)

    @field_validator("base_url")
    @classmethod
    def base_url_policy(cls, value):
        return normalize_url(value) if value else value

    @field_validator("model_name")
    @classmethod
    def safe_model_name(cls, value):
        if value and not MODEL_NAME.fullmatch(value):
            raise ValueError()
        return value

    @model_validator(mode="after")
    def provider_policy(self):
        if self.provider == "deepseek" and self.base_url not in (
            "", DEEPSEEK_BASE, DEEPSEEK_BASE+"/v1",
        ):
            raise ValueError()
        if self.mode == "real" and (not self.model_name or not self.base_url):
            raise ValueError()
        return self


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def create_app(port=8765, state=None):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    origin = f"http://127.0.0.1:{port}"
    session = secrets.token_urlsafe(32)
    state = DemoState() if state is None else state
    registry = Registry(state.directory, ROOT / "data_provenance.json")
    registry.recover()
    workbench = ContractWorkbench()
    settings_notice = None
    connection = None

    def validate_settings(raw):
        candidate = Settings.model_validate(raw)
        if any(state.contains_secret(value) for value in (candidate.model_name, candidate.base_url)):
            raise ValueError()
        return candidate

    try:
        settings = validate_settings(state.read_settings())
    except FileNotFoundError:
        settings = Settings()
    except (OSError, ValueError, RecursionError):
        settings = Settings()
        settings_notice = "无法恢复已保存设置，当前使用 Mock 默认配置。"

    grants = {}
    history = deque(maxlen=30)
    busy = False
    transports = {"mock": MockClient(), "real": CompatibleChatClient(state)}

    @app.middleware("http")
    async def local_only(request, call_next):
        headers = request.headers
        origins = headers.getlist("origin")
        api_request = request.url.path.startswith("/api/")
        if (request.client is None or request.client.host != "127.0.0.1"
                or headers.getlist("host") != [f"127.0.0.1:{port}"]
                or (api_request and headers.get("sec-fetch-site") not in (None, "same-origin"))
                or (api_request and origins not in ([], [origin]))):
            response = JSONResponse({"error": "仅接受此服务的本机页面请求。"}, status_code=403)
        elif request.method != "GET":
            tokens = headers.getlist("x-p3-session")
            if origins != [origin] or len(tokens) != 1 or not hmac.compare_digest(tokens[0].encode(), session.encode()):
                response = JSONResponse({"error": "本地页面会话校验失败。"}, status_code=403)
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        return response

    @app.exception_handler(ApiError)
    async def on_api_error(_request, exc):
        return JSONResponse({"error": str(exc)}, status_code=exc.status)

    @app.exception_handler(RegistryError)
    @app.exception_handler(ContractError)
    @app.exception_handler(ContractReviewError)
    async def on_contract_error(_request, exc):
        return JSONResponse({"error": str(exc)}, status_code=422)

    @app.get("/")
    async def index():
        return FileResponse(ROOT / "index.html", media_type="text/html",
                            headers={"Content-Security-Policy": "frame-ancestors 'none'"})

    def status():
        key_state, key = credential_for(state, settings)
        return {"settings": settings.model_dump(), "api_key_configured": bool(key),
                "credential_state": key_state, "settings_notice": settings_notice,
                "stored_credential": key_state in {"protected", "address_mismatch", "unreadable"},
                "real_ready": bool(key and settings.base_url and settings.model_name),
                "connection": connection, "history": list(history)}

    @app.get("/api/status")
    async def get_status():
        return {**status(), "session": session}

    async def body(request, limit=MAX_BODY):
        if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise ApiError(415, "请求须为 JSON。")
        buffer = bytearray()
        async for chunk in request.stream():
            if len(buffer) + len(chunk) > limit:
                raise ApiError(413, "请求内容超过大小限制。")
            buffer.extend(chunk)
        try:
            value = parse_strict_json(buffer)
        except (ValueError, UnicodeError, RecursionError) as exc:
            raise ApiError(400, "请求 JSON 格式无效。") from exc
        if type(value) is not dict:
            raise ApiError(422, "请求格式无效。")
        return value

    @app.post("/api/contract-review")
    async def contract_review(request: Request):
        # Independent from V1 task registry, models and saved state.
        return review_contract(await body(request, CONTRACT_REVIEW_MAX_REQUEST))

    @app.get("/api/contract-workbench")
    async def contract_workbench_index():
        return workbench.catalogue()

    @app.post("/api/contract-workbench/preview")
    async def contract_workbench_preview(request: Request):
        return workbench.preview(await body(request, MAX_ARCHIVE_REQUEST))

    @app.post("/api/contract-workbench/run")
    async def contract_workbench_run(request: Request):
        return workbench.execute(await body(request, 4096))

    @app.post("/api/contract-workbench/import")
    async def contract_workbench_import(request: Request):
        return workbench.import_archive(await body(request, MAX_ARCHIVE_REQUEST))

    @app.get("/api/contract-workbench/run/{run_id}")
    async def contract_workbench_replay(run_id: str):
        return workbench.replay(run_id)

    @app.get("/api/contract-workbench/run/{run_id}/archive")
    async def contract_workbench_archive(run_id: str):
        return Response(workbench.archive(run_id), media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="'+run_id+'.zip"'})

    @app.get("/api/contract-workbench/sample/{sample_id}/archive")
    async def contract_workbench_sample_archive(sample_id: str):
        return Response(workbench.sample_archive(sample_id), media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="synthetic-'+sample_id+'.zip"'})

    @app.post("/api/contract-workbench/compare")
    async def contract_workbench_compare(request: Request):
        return workbench.compare(await body(request, 4096))


    @app.get("/api/registry")
    async def registry_index():
        return registry.index()

    @app.post("/api/registry/object")
    async def registry_object(request: Request):
        return registry.object_save(await body(request, 32768))

    @app.post("/api/registry/task")
    async def registry_task(request: Request):
        return registry.create_task(await body(request, 34 * 1024 * 1024))

    @app.post("/api/registry/teaching-demo")
    async def registry_teaching_demo(request: Request):
        raw = await body(request, 4096)
        if raw:
            raise ApiError(422, "教学演示只能加载内置归档，不接受自定义对象、路径或运行。")
        return registry.load_teaching_demo()

    @app.post("/api/registry/archive")
    async def registry_archive(request: Request):
        raw = await body(request, 4096)
        if raw.get("table") not in ("objects", "tasks") or not isinstance(raw.get("id"), str):
            raise ApiError(422, "归档参数无效。")
        return registry.archive_item(raw["table"], raw["id"])

    @app.post("/api/registry/materials")
    async def registry_materials(request: Request):
        raw = await body(request, 34 * 1024 * 1024)
        return registry.supplement(raw)

    @app.get("/api/registry/task/{task_id}/material/{material_id}")
    async def registry_material(task_id: str, material_id: str):
        meta, content = registry.material(task_id, material_id)
        return Response(content, media_type="application/octet-stream",
                        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(meta["name"], safe="")})

    @app.get("/api/registry/task/{task_id}")
    async def registry_detail(task_id: str, include_run: bool = False, verify: bool = False):
        return registry.detail(task_id, include_run, verify or include_run)

    @app.post("/api/settings")
    async def change_settings(request: Request):
        nonlocal settings, settings_notice, connection
        raw = await body(request)
        if busy:
            raise ApiError(409, "请等待当前分析结束后再保存设置。")
        try:
            candidate = validate_settings(raw)
        except (ValidationError, ValueError) as exc:
            raise ApiError(422, "设置无效。请核对供应商、HTTPS 地址、模型名称及数值范围。凭据请在 API Key 区域另行保存。") from exc
        try:
            state.write_settings(candidate.model_dump())
        except OSError as exc:
            raise ApiError(500, "无法保存本机设置，请检查 Windows 用户配置目录的写入权限。") from exc
        settings = candidate
        settings_notice = None
        connection = None
        grants.clear()
        return status()

    @app.post("/api/credential")
    async def change_credential(request: Request):
        nonlocal connection
        raw = await body(request, 4096)
        operation = raw.get("operation")
        expected = {"operation", "provider", "base_url"}
        if operation == "save":
            expected.add("api_key")
        if operation not in ("save", "clear") or set(raw) != expected:
            raise ApiError(422, "凭据操作格式无效。")
        if busy:
            raise ApiError(409, "请等待当前分析结束后再管理凭据。")
        if (raw.get("provider"), raw.get("base_url")) != (settings.provider, settings.base_url):
            raise ApiError(409, "模型设置已变化。请刷新页面，并核对当前供应商与地址。")
        if operation == "save":
            key = raw["api_key"]
            if not settings.base_url or not key_valid(key):
                raise ApiError(422, "请先保存 HTTPS 地址，并输入 8–1024 个无空格的可打印字符。")
            if any(key in value for value in (settings.base_url, settings.model_name)):
                raise ApiError(422, "凭据与公开设置重复，请核对输入。")
        try:
            if operation == "save":
                state.save_key(settings.provider, settings.base_url, key)
            else:
                state.clear_key(settings.provider)
        except (OSError, ValueError) as exc:
            raise ApiError(500, "无法处理本机凭据，请检查当前 Windows 用户的凭据存储权限。") from exc
        connection = None
        grants.clear()
        return status()

    @app.post("/api/prepare")
    async def prepare(request: Request):
        raw = await body(request)
        if set(raw) - {"task", "packet", "evidence_index", "question", "review_id"}:
            raise ApiError(422, "分析请求含未定义字段。")
        task = raw.get("task")
        context = project(raw.get("packet"), raw.get("evidence_index"), task, raw.get("question"))
        review_id = raw.get("review_id")
        binding = None
        if review_id is not None:
            if not isinstance(review_id, str) or context.intent in ("test", "outside"):
                raise ApiError(422, "任务分析参数无效。")
            binding = registry.review(review_id, context.run_id)
            files = raw["packet"]["source"].get("artifacts")
            if not isinstance(files, list) or len(files) != 3 or any(not isinstance(v,dict) for v in files):
                raise ApiError(422, "缺少任务关联运行工件。")
            expected = registry.archive[context.run_id]
            actual = {v["artifact"]: (v.get("sha256"),v.get("bytes")) for v in files if isinstance(v.get("artifact"),str)}
            if actual != {name:(item["sha256"],item["bytes"]) for name,item in expected.items()}:
                raise ApiError(422, "任务关联运行指纹不匹配。")
            context = bound_project(binding,raw["packet"],task,raw.get("question"))
        snapshot = settings
        if snapshot.mode == "real" and context.intent != "outside" and not real_ready(snapshot, state):
            raise ApiError(409, "真实模式尚未配置完成。请核对本机凭据、服务地址和模型名称。")
        now = time.monotonic()
        for key, (deadline, *_rest) in list(grants.items()):
            if deadline <= now:
                grants.pop(key, None)
        if len(grants) >= 24:
            grants.pop(next(iter(grants)))
        token = secrets.token_urlsafe(32)
        grants[token] = (now + 120, snapshot, context, task, review_id, binding)
        external = snapshot.mode == "real" and context.intent != "outside"
        preview = request_messages(context)[1]["content"] if external else None
        if preview is not None and state.contains_secret(preview):
            grants.pop(token, None)
            raise ApiError(422, "脱敏数据与本机凭据冲突，未形成真实请求。")
        return {
            "grant": token, "requires_confirmation": external, "run_id": context.run_id,
            "task": task, "mode": snapshot.mode,
            "destination": snapshot.base_url + "/chat/completions" if external else None,
            "model_name": snapshot.model_name if external else ("p3-demo-mock" if snapshot.mode == "mock" else None),
            "max_output_tokens": snapshot.max_output_tokens if external else None,
            "timeout_seconds": snapshot.timeout_seconds if external else None,
            "preview": preview,
        }

    @app.post("/api/run")
    async def run(request: Request):
        nonlocal busy, connection
        raw = await body(request)
        grant = raw.get("grant")
        if set(raw) != {"grant", "confirmed"} or not isinstance(grant, str) or type(raw.get("confirmed")) is not bool:
            raise ApiError(422, "执行请求格式无效。")
        entry = grants.pop(grant, None)
        if entry is None or entry[0] <= time.monotonic() or entry[1] is not settings:
            raise ApiError(409, "请求预览已过期或已使用，请重新预览。")
        _, snapshot, context, task, review_id, binding = entry
        external = snapshot.mode == "real" and context.intent != "outside"
        if external and not raw["confirmed"]:
            raise ApiError(403, "真实请求须经本次确认。")
        if busy:
            raise ApiError(409, "当前已有一个分析请求。")
        if review_id:
            registry.review(review_id, context.run_id, expected=binding)
        busy = True
        start = time.perf_counter()
        reply = output = failure = None
        model = None
        try:
            if context.intent == "outside":
                output = validate_output(suggested(context), context)
            else:
                model = snapshot.model_name if external else "p3-demo-mock"
                reply = await transports[snapshot.mode].evaluate(snapshot, context)
                output = validate_output(reply.content, context)
        except ModelFailure as exc:
            failure = exc
        except ContractError as exc:
            failure = ModelFailure("UNVERIFIED_OUTPUT", str(exc))
        except Exception:
            failure = ModelFailure("LOCAL_ERROR", "本地模型适配器处理失败。")
        finally:
            busy = False
        if output and context.intent not in ("test", "outside"):
            if "SIMULATION" in context.catalog and context.catalog["SIMULATION"] not in output["limitations"]:
                output["limitations"].append(context.catalog["SIMULATION"])
            if "NO_OVERALL" in context.catalog and context.catalog["NO_OVERALL"] not in output["limitations"]:
                output["limitations"].append(context.catalog["NO_OVERALL"])
        if output and not binding and context.intent not in ("test", "outside"):
            output["limitations"].append("未绑定登记任务，仅解释提交摘要，未核实其规则结论。")
        if output and binding:
            for key, text in context.catalog.items():
                if key.startswith("MISSING_") and text not in output["uncertainties"]:
                    output["uncertainties"].append(text)
            output["limitations"].extend(binding["verification"]["limitations"])
        record = dict(
            request_id=secrets.token_hex(16),
            run_id=context.run_id, task=task, mode=snapshot.mode,
            model_name=reply.model_name if reply else ((failure.model_name if failure else None) or model),
            status=failure.status if failure else ("OUT_OF_SCOPE" if context.intent == "outside" else "OK"),
            elapsed_ms=round((time.perf_counter() - start)*1000, 2),
            usage=reply.usage if reply else (failure.usage if failure else None),
        )
        if external:
            connection = {"ok": failure is None, "status": record["status"],
                          "message": str(failure) if failure else None}
        if review_id:
            identity = {k:v for k,v in snapshot.model_dump().items() if k in {"provider","mode","base_url","model_name"}}
            config_id = hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:24]
            if not registry.finish(review_id,output,record,config_id,binding):
                raise ApiError(409,"分析期间证据变化，结果未保存。")
        history.appendleft(record)
        return JSONResponse({"analysis": output, "request": record,
                             "error": str(failure) if failure else None},
                            status_code=502 if failure else 200)

    return app
