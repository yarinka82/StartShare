from .models import  ActorType, DataAccessLog


def log_access(actor, *, table, action, purpose, ids=None, subject_user_id=None):
    """Одна запись на одно обращение к ПДн. actor=None означает system."""
    if actor is None or not getattr(actor, "is_authenticated", False):
        actor_user, actor_type = None, ActorType.SYSTEM
    else:
        actor_user, actor_type = actor, actor.role  # startup / investor / staff

    ids = list(ids) if ids is not None else None
    return DataAccessLog.objects.create(
        actor_user=actor_user,
        actor_type=actor_type,
        action=action,
        target_table=table,
        target_id=ids[0] if ids and len(ids) == 1 else None,  # null для списков
        subject_user_id=subject_user_id,
        subject_count=len(ids) if ids is not None else 1,
        purpose=purpose,
    )