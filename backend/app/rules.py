"""Ticket lifecycle and serialization rules."""
from .models import Asset, AuditEvent, Article, Comment, Ticket, User, now

SLA_HOURS = {"urgent": 4, "high": 12, "normal": 48, "low": 120}
TERMINAL = {"resolved", "closed"}
TRANSITIONS = {
    "open": {"in_progress", "waiting", "resolved"},
    "in_progress": {"open", "waiting", "resolved"},
    "waiting": {"open", "in_progress", "resolved"},
    "resolved": {"in_progress", "closed"},
    "closed": set(),
}


def staff(user: User) -> bool:
    return user.role in {"technician", "admin"}


def can_transition(current: str, new: str) -> bool:
    return current == new or new in TRANSITIONS[current]


def due_at(created: int, priority: str) -> int:
    return created + SLA_HOURS[priority] * 3600


def user_json(user: User | None):
    if user is None:
        return None
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


def user_brief(user: User | None):
    return None if user is None else {"id": user.id, "name": user.name}


def audit(db, user, entity, entity_id, action, detail):
    db.add(AuditEvent(actor_id=user.id, entity=entity, entity_id=entity_id, action=action,
                      detail=detail, created_at=now()))


def ticket_json(db, ticket: Ticket, include_comments=False):
    value = {
        "id": ticket.id, "subject": ticket.subject, "description": ticket.description,
        "category": ticket.category, "priority": ticket.priority, "status": ticket.status,
        "requester": user_brief(db.get(User, ticket.requester_id)),
        "assignee": user_brief(db.get(User, ticket.assignee_id)) if ticket.assignee_id else None,
        "asset_id": ticket.asset_id, "created_at": ticket.created_at, "updated_at": ticket.updated_at,
        "due_at": ticket.due_at, "resolved_at": ticket.resolved_at,
    }
    if include_comments:
        from sqlalchemy import select
        comments = db.scalars(select(Comment).where(Comment.ticket_id == ticket.id)
                              .order_by(Comment.created_at, Comment.id)).all()
        value["comments"] = [{
            "id": c.id, "author": user_brief(db.get(User, c.author_id)), "body": c.body,
            "created_at": c.created_at,
        } for c in comments]
    return value


def asset_json(asset: Asset):
    return {key: getattr(asset, key) for key in ("id", "tag", "name", "type", "location", "status", "created_at", "updated_at")}


def article_json(db, article: Article):
    return {"id": article.id, "title": article.title, "category": article.category, "body": article.body,
            "author": user_brief(db.get(User, article.author_id)), "updated_at": article.updated_at}


def audit_json(db, event: AuditEvent):
    return {"id": event.id, "actor": user_brief(db.get(User, event.actor_id)), "entity": event.entity,
            "entity_id": event.entity_id, "action": event.action, "detail": event.detail, "created_at": event.created_at}
