"""Opt-in SDK observer; never returns directives or reads conversation history."""
import logging
from hermes_sdk import Plugin, HookContext, turn
from hermes_sdk.hooks import TurnInput
from .ledger import append, sanitize, user_text

plugin = Plugin()
log = logging.getLogger(__name__)


def fact(value, source):
    return {'value': value, 'source': source if value is not None else 'unavailable'}


@plugin.on(turn.before_start)
def capture(ctx: HookContext, event: TurnInput) -> None:
    try:
        settings = ctx.services.settings
        if settings.get('capture', False) is not True:
            return
        # Local interactive surfaces only. Do not capture child-agent instructions.
        if event.platform not in ('cli', 'tui', 'desktop') or event.parent_session_id:
            return
        if not event.session_id or not event.turn_id:
            return
        text = user_text(event.user_message)
        if text is None or len(text) > 100_000:
            return
        if text.lstrip().startswith('/ledger-private'):
            return
        # Host redaction is mandatory; failure skips capture instead of saving raw text.
        def clean(value):
            return sanitize(ctx.services.redaction.redact(value))
        text = clean(text)
        def label(key):
            value = settings.get(key, None)
            return clean(value[:512]) if isinstance(value, str) and value.strip() else None
        # Project and agent labels are explicitly operator asserted, never inferred from cwd.
        metadata = {
            'agent': fact('Hermes Agent', 'plugin runtime integration'),
            'agent_label': fact(label('agent_label'), 'operator settings.agent_label'),
            'project': fact(label('project'), 'operator settings.project'),
            'model': fact(clean(event.model) if event.model else None, 'turn.before_start.model; requested, not response model'),
            'platform': fact(event.platform, 'turn.before_start.platform'),
            'session': fact(clean(str(event.session_id)), 'turn.before_start.session_id'),
            'turn': fact(clean(str(event.turn_id)), 'turn.before_start.turn_id'),
            'time': {'source': 'local UTC wall clock at ledger insertion; not original message time', 'field': 'captured_at'},
            'prompt': {'source': 'turn.before_start.user_message; explicit text blocks only', 'redaction': 'Hermes redaction service plus local patterns'},
        }
        append(ctx.services.data_dir / 'ledger.sqlite3', session_id=metadata['session']['value'],
               turn_id=metadata['turn']['value'], prompt=text, metadata=metadata)
    except Exception:
        # No exception details: paths or rejected values could contain private information.
        log.warning('prompt-ledger: capture skipped; check storage/settings locally (details withheld)')
    return None
