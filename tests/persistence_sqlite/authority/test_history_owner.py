"""``same_history_owner``: whether a chain member is history the authorizer of the chain's anchor controls."""

import pytest

from persistence import ProofRejected, SessionId
from persistence.authority.vocabulary import OwnerRule
from persistence.sqlite.authority._binding_history import same_history_owner
from tests.fixtures.storage_seed import seed_session


def test_rows_the_resume_adopts_take_sidebar_edits(store):
    for sid, source, user_id in (('old-desktop', 'desktop', None), ('old-oneshot', 'oneshot', None),
                                 ('old-desktop-nastech', 'desktop', 'nastech:account'),
                                 ('old-desktop-foreign', 'desktop', 'telegram:42'),
                                 ('old-cli-nastech', 'cli', 'nastech:account'), ('api-row', 'api_server', None)):
        seed_session(store, sid, source, user_id=user_id)
    with store.holder()._read_ctx() as conn:
        assert same_history_owner(conn, 'old-desktop', 'old-desktop-nastech') is True


def test_a_login_labelled_desktop_row_belongs_to_that_login_only(store):
    seed_session(store, 'alice-row', 'desktop', user_id='basic:alice')
    seed_session(store, 'oidc-row', 'desktop', user_id='oidc:alice')
    with store.holder()._read_ctx() as conn:
        # Not an anonymous chain member either: a no-owner anchor does not reach it.
        assert same_history_owner(conn, 'alice-row', 'alice-row') is True
    seed_session(store, 'plain', 'desktop')
    with store.holder()._read_ctx() as conn:
        assert same_history_owner(conn, 'plain', 'alice-row') is False


def test_a_gui_row_a_dashboard_nastech_login_stamped_is_the_host_owners(store):
    """#148004: a dashboard socket stamped its Nastech sign-in as ``nastech:<user>`` on the ``gui`` row it
    created. The host owner (Desktop, and every login through ``principal_subject``) edits it; another
    OS user, another login label, an owner-less rule and a ``nastech:`` stamp on a ``cli`` row stay refused."""
    rule = OwnerRule(host_subject='uid:501', login_providers=frozenset({'basic', 'nastech'}), messaging_labels=frozenset())
    seed_session(store, 'gui-nastech', 'gui', user_id='nastech:alice')
    seed_session(store, 'cli-nastech', 'cli', user_id='nastech:alice')

    def authorize(sid, subject, owner=rule):
        return store.bindings.authorize_history(session_id=SessionId(sid), profile_id='default', subject=subject,
                                                may_create=True, native_transport=False, owner=owner)
    assert authorize('gui-nastech', 'uid:501') is True
    assert authorize('gui-nastech', 'auth:v1:["nastech","","alice"]') is True
    for sid, subject, owner in (('gui-nastech', 'uid:502', rule), ('gui-nastech', 'auth:v1:["nastech","","bob"]', rule),
                                ('gui-nastech', 'uid:501', None), ('cli-nastech', 'uid:501', rule)):
        with pytest.raises(ProofRejected):
            authorize(sid, subject, owner)
