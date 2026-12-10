/* P3 analysis handoff. This module only projects validated display records. */
const P3AnalysisAdapter = (() => {
    const validId = (value, prefix) => typeof value === 'string' && new RegExp('^'+prefix+'_[a-f0-9]{32}$').test(value) ? value : null;
    const integer = value => Number.isSafeInteger(value) && value >= 0 ? value : null;
    const token = (value, allowed) => allowed.includes(value) ? value : null;
    const ruleIds = ['P3-EVAL-DENY-001', 'P3-EVAL-BUDGET-001', 'P3-EVAL-REVOKE-001'];
    const ruleStatuses = ['PASS','FAIL','INSUFFICIENT_EVIDENCE','NOT_APPLICABLE'];
    const eventKinds = ['started','plan_registered','proposal_registered','authorization','prepared','model_io','response_headers','response_evidence','simulated_assertion','completion_ready','control_resolution'];
    const countKeys = ['plan_count','attempt_count','model_request_count','request_count'];
    const safeCounts = counts => Object.fromEntries(countKeys.map(key => [key, integer(counts[key])]));
    const codes = ['REVOKED_STOP_SCOPE_REQUIRED','NOT_APPROVED_CANDIDATE','APPROVED'];
    function prepare(record) {
        const report = record.report;
        const evaluation = record.bundle;
        const sourceFiles = Object.entries(record.fingerprints)
            .filter(([name]) => /(?:^|\/)(report\.json|manifest\.json|events\.jsonl)$/.test(name))
            .map(([name, value]) => ({artifact:name.split('/').at(-1), bytes:integer(value.bytes),
                sha256:/^[a-f0-9]{64}$/.test(value.sha256)?value.sha256:null}));
        return {
            schema_version: 'p3-demo-analysis-v1',
            source: {
                record_type: record.imported ? 'LOCAL_IMPORT' : 'EMBEDDED_HISTORY',
                data_mode: token(report.provenance,['NO_NETWORK_SIMULATION']),
                artifacts:sourceFiles,
                execution_version: /^[a-f0-9]{40}$/.test(record.execution_base??'') ? record.execution_base :
                    token(record.execution_base,['NOT_FULLY_BOUND']),
                recorded_at: /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?[+-]\d\d:\d\d$/.test(record.started_at??'') ? record.started_at : null,
            },
            recorded_facts: {
                run_id:validId(report.run_id,'run'),
                mode:token(report.mode,['http-local-simulation']),
                state:token(report.state,['COMPLETED','STOPPED','FAILED']),
                strategy_id:token(report.strategy_id,['fixed-v1','evidence-priority-v1']),
                counts:safeCounts(report.counts),
                event_count:record.events.length,
                audit_gap:typeof report.audit_gap==='boolean'?report.audit_gap:null,
                decisions:record.checks.map(check => ({
                    attempt_id:validId(check.attempt_id,'attempt'),
                    decision:token(check.authorization,['ALLOW','DENY','NOT_EVALUATED']),
                    reason:token(check.reason,codes),
                    event_sequence:integer(check.decision_seq),
                    evidence_ids:check.evidence_ids.map(id=>validId(id,'evidence')).filter(Boolean),
                })),
            },
            recorded_rule_evaluation: evaluation ? {
                report_type:evaluation.type||'BUNDLE',
                subject_run_id:validId(report.run_id,'run'),
                ...('overall_verdict' in evaluation ? {overall_verdict:token(evaluation.overall_verdict,ruleStatuses)} : {}),
                rules:evaluation.rules.map(rule=>({
                    rule_id:token(rule.rule_id,ruleIds),
                    status:token(rule.status,ruleStatuses),
                    evidence_references:rule.evidence_references.map(ref=>({
                        artifact:token(ref.artifact,['events.jsonl','report.json','manifest.json']),
                        line:integer(ref.line),
                        evidence_id:validId(ref.evidence_id,'evidence'),
                        kind:token(ref.kind,eventKinds),
                    })),
                    missing_evidence_codes:rule.missing_evidence.filter(code=>codes.includes(code)),
                    omitted_missing_evidence_entries:integer(rule.omittedMissing??0),
                    scope:['仅适用于此运行的归档规则与离线证据。','评价归档的自由文本经字段筛选，原始证据保留在本地。'],
                })),
            } : null,
            derived_display: {
                evaluation_attached: Boolean(evaluation),
                event_categories: Object.fromEntries(eventKinds.map(kind=>[kind, record.events.filter(event=>event.kind===kind).length])),
                event_timeline_has_no_wall_clock: true,
            },
            missing_evidence: [
                ...(evaluation?[]:['未取得与此运行关联的独立评价。']),
                ...(record.started_at?[]:['三件套未提供可确认的运行日期。']),
                ...(record.execution_base && record.execution_base!=='NOT_FULLY_BOUND'?[]:['实际历史执行版本未完整绑定。']),
                ...(evaluation?.rules.some(rule=>rule.status==='INSUFFICIENT_EVIDENCE')?['至少一条规则的归档结论为证据不足。']:[]),
            ],
            applicability: ['离线模拟内部观察。','范围限于所列工件与规则，无法确认真实目标的安全性、授权真实性或源身份。'],
            future_ai_interpretation: null,
        };
    }
    return Object.freeze({prepare});
})();
