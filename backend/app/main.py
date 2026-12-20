"""REST API with explicit employee, technician, and administrator permissions."""
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import rules, schemas
from .models import Article, Asset, AuditEvent, Base, Comment, SessionToken, Ticket, User, make_engine, now, session_factory
from .security import get_session_user, hash_password, issue_session, token_digest, verify_password

# A dummy hash avoids skipping password verification when an account does not exist.
DUMMY_HASH = hash_password("unused-dummy-password")
bearer = HTTPBearer(auto_error=False)


def create_app(database=None):
    engine = make_engine(database)
    factory = session_factory(engine)

    @asynccontextmanager
    async def lifespan(_app):
        Base.metadata.create_all(engine)
        yield
        engine.dispose()

    api = FastAPI(title="DeskOps API", version="1.0.0", lifespan=lifespan)

    @api.middleware("http")
    async def cache_policy(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def get_db():
        with factory() as db:
            yield db

    DB = Annotated[Session, Depends(get_db)]

    def authenticated(db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
        user = get_session_user(db, credentials.credentials) if credentials else None
        if user is None:
            raise HTTPException(401, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"})
        return user

    Current = Annotated[User, Depends(authenticated)]

    def require_staff(user: Current):
        if not rules.staff(user):
            raise HTTPException(403, "Technician or administrator access required.")
        return user

    def require_admin(user: Current):
        if user.role != "admin":
            raise HTTPException(403, "Administrator access required.")
        return user

    Staff = Annotated[User, Depends(require_staff)]
    Admin = Annotated[User, Depends(require_admin)]

    def commit(db: Session, conflict="This record already exists."):
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, conflict)

    def get_ticket(db, user, ticket_id):
        ticket = db.get(Ticket, ticket_id)
        if not ticket or (not rules.staff(user) and ticket.requester_id != user.id):
            raise HTTPException(404, "Ticket not found.")
        return ticket

    @api.get("/api/health")
    def health():
        return {"status": "ok"}

    @api.post("/api/auth/login")
    def login(data: schemas.Login, db: DB):
        user = db.scalar(select(User).where(User.email == data.email))
        valid = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
        if not user or not valid:
            raise HTTPException(401, "Invalid email or password.")
        token = issue_session(db, user)
        commit(db)
        return {"token": token, "user": rules.user_json(user)}

    @api.get("/api/auth/me")
    def me(user: Current):
        return rules.user_json(user)

    @api.post("/api/auth/logout")
    def logout(user: Current, db: DB, credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]):
        db.execute(delete(SessionToken).where(SessionToken.digest == token_digest(credentials.credentials)))
        commit(db)
        return {"ok": True}

    @api.get("/api/users")
    def list_users(_user: Staff, db: DB):
        return [rules.user_json(u) for u in db.scalars(select(User).order_by(User.name)).all()]

    @api.post("/api/users", status_code=201)
    def create_user(data: schemas.NewUser, user: Admin, db: DB):
        new_user = User(name=data.name, email=data.email, role=data.role, password_hash=hash_password(data.password))
        db.add(new_user)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Email is already registered.")
        rules.audit(db, user, "user", new_user.id, "created", f"Added {data.role} account.")
        commit(db)
        return rules.user_json(new_user)

    @api.get("/api/tickets")
    def list_tickets(user: Current, db: DB, status: schemas.Status | None = None,
                     priority: schemas.Priority | None = None, q: str = Query("", max_length=100)):
        stmt = select(Ticket)
        if not rules.staff(user):
            stmt = stmt.where(Ticket.requester_id == user.id)
        if status:
            stmt = stmt.where(Ticket.status == status)
        if priority:
            stmt = stmt.where(Ticket.priority == priority)
        if q:
            stmt = stmt.where(Ticket.subject.icontains(q, autoescape=True))
        tickets = db.scalars(stmt.order_by(Ticket.updated_at.desc(), Ticket.id.desc()).limit(500)).all()
        return [rules.ticket_json(db, ticket) for ticket in tickets]

    @api.post("/api/tickets", status_code=201)
    def create_ticket(data: schemas.NewTicket, user: Current, db: DB):
        # Only staff may link inventory records; employees cannot enumerate asset IDs.
        if data.asset_id is not None:
            if not rules.staff(user):
                raise HTTPException(403, "Only staff can link an inventory asset.")
            if not db.get(Asset, data.asset_id):
                raise HTTPException(404, "Asset not found.")
        timestamp = now()
        ticket = Ticket(**data.model_dump(), status="open", requester_id=user.id,
                        created_at=timestamp, updated_at=timestamp, due_at=rules.due_at(timestamp, data.priority))
        db.add(ticket)
        db.flush()
        rules.audit(db, user, "ticket", ticket.id, "created", "Opened ticket.")
        commit(db)
        return rules.ticket_json(db, ticket, True)

    @api.get("/api/tickets/{ticket_id}")
    def ticket_detail(ticket_id: int, user: Current, db: DB):
        return rules.ticket_json(db, get_ticket(db, user, ticket_id), True)

    @api.patch("/api/tickets/{ticket_id}")
    def update_ticket(ticket_id: int, data: schemas.TicketUpdate, user: Staff, db: DB):
        ticket = get_ticket(db, user, ticket_id)
        changes = data.model_dump(exclude_unset=True)
        detail = []
        if "status" in changes:
            if data.status is None or not rules.can_transition(ticket.status, data.status):
                raise HTTPException(409, "Invalid ticket status transition.")
            if ticket.status != data.status:
                detail.append(f"Status: {ticket.status} → {data.status}")
                if data.status == "resolved":
                    ticket.resolved_at = now()
                elif data.status not in rules.TERMINAL:
                    ticket.resolved_at = None
                ticket.status = data.status
        if "priority" in changes:
            if data.priority is None:
                raise HTTPException(422, "Priority cannot be empty.")
            if ticket.priority != data.priority:
                detail.append(f"Priority: {ticket.priority} → {data.priority}")
                ticket.priority = data.priority
                ticket.due_at = rules.due_at(ticket.created_at, ticket.priority)
        if "assignee_id" in changes:
            assignee = db.get(User, data.assignee_id) if data.assignee_id else None
            if data.assignee_id and (not assignee or not rules.staff(assignee)):
                raise HTTPException(422, "Assign to a technician or administrator.")
            if ticket.assignee_id != data.assignee_id:
                ticket.assignee_id = data.assignee_id
                detail.append(f"Assigned to {assignee.name if assignee else 'unassigned'}")
        if detail:
            ticket.updated_at = now()
            rules.audit(db, user, "ticket", ticket.id, "updated", "; ".join(detail))
            commit(db)
        return rules.ticket_json(db, ticket, True)

    @api.post("/api/tickets/{ticket_id}/comments", status_code=201)
    def add_comment(ticket_id: int, data: schemas.NewComment, user: Current, db: DB):
        ticket = get_ticket(db, user, ticket_id)
        if ticket.status == "closed":
            raise HTTPException(409, "Closed tickets do not accept comments.")
        comment = Comment(ticket_id=ticket.id, author_id=user.id, body=data.body)
        db.add(comment)
        ticket.updated_at = now()
        rules.audit(db, user, "ticket", ticket.id, "commented", "Added a conversation comment.")
        commit(db)
        return rules.ticket_json(db, ticket, True)

    @api.get("/api/assets")
    def list_assets(_user: Staff, db: DB):
        return [rules.asset_json(a) for a in db.scalars(select(Asset).order_by(Asset.tag).limit(500)).all()]

    @api.post("/api/assets", status_code=201)
    def create_asset(data: schemas.NewAsset, user: Staff, db: DB):
        asset = Asset(**data.model_dump())
        db.add(asset)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Asset tag already exists.")
        rules.audit(db, user, "asset", asset.id, "created", f"Registered asset {asset.tag}.")
        commit(db)
        return rules.asset_json(asset)

    @api.patch("/api/assets/{asset_id}")
    def update_asset(asset_id: int, data: schemas.AssetUpdate, user: Staff, db: DB):
        asset = db.get(Asset, asset_id)
        if not asset:
            raise HTTPException(404, "Asset not found.")
        changes = data.model_dump(exclude_unset=True)
        if any(value is None for value in changes.values()):
            raise HTTPException(422, "Asset fields cannot be empty.")
        changed = [key for key, value in changes.items() if getattr(asset, key) != value]
        for key in changed:
            setattr(asset, key, changes[key])
        if changed:
            asset.updated_at = now()
            rules.audit(db, user, "asset", asset.id, "updated", f"Updated {', '.join(changed)} for {asset.tag}.")
            commit(db)
        return rules.asset_json(asset)

    @api.get("/api/articles")
    def list_articles(_user: Current, db: DB):
        return [rules.article_json(db, a) for a in db.scalars(select(Article).order_by(Article.updated_at.desc()).limit(500)).all()]

    @api.post("/api/articles", status_code=201)
    def create_article(data: schemas.NewArticle, user: Staff, db: DB):
        article = Article(**data.model_dump(), author_id=user.id)
        db.add(article)
        db.flush()
        rules.audit(db, user, "article", article.id, "created", "Published a knowledge-base article.")
        commit(db)
        return rules.article_json(db, article)

    @api.get("/api/audit")
    def audit_log(_user: Staff, db: DB):
        return [rules.audit_json(db, event) for event in db.scalars(
            select(AuditEvent).order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(200)
        ).all()]

    return api


app = create_app()
