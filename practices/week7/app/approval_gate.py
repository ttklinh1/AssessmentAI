"""The only application-code boundary for report writes/sends."""
class ApprovalRequiredError(PermissionError): pass

def require_approved(store, report_id: str):
    report = store.get_report(report_id)
    if report['state'] != 'approved':
        raise ApprovalRequiredError(
            f'Action blocked: report {report_id} state is {report["state"]}; approval is required.'
        )
    return report

def execute_report_action(store, report_id: str, action: str, actor_id: str, handler):
    if action not in {'send', 'update'}:
        raise ValueError('Unsupported report action')
    report = require_approved(store, report_id)
    # Gate check occurs immediately before the side effect.
    result = handler(report)
    store.record_approved_action(report_id, actor_id, action)
    return {'report_id': report_id, 'action': action, 'status': 'completed', 'result': result}

def send_report(store, report_id: str, actor_id: str, sender):
    return execute_report_action(store, report_id, 'send', actor_id, sender)

def update_report(store, report_id: str, actor_id: str, updater):
    return execute_report_action(store, report_id, 'update', actor_id, updater)
