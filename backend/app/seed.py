"""Create a local administrator or explicitly seed fictional demonstration data."""
import argparse
import getpass

from sqlalchemy import select

from .models import Article, Asset, Base, Comment, Ticket, User, make_engine, now, session_factory
from .rules import audit, due_at
from .schemas import NewUser
from .security import hash_password


def add_user(db, name, email, role, password):
    data = NewUser(name=name, email=email, role=role, password=password)
    user = User(name=data.name, email=data.email, role=data.role, password_hash=hash_password(data.password))
    db.add(user)
    db.flush()
    return user


def seed_demo(db):
    if db.scalar(select(User.id).limit(1)) is not None:
        raise ValueError("Demo seed requires an empty user database.")
    password = "deskops-demo-2026"
    admin = add_user(db, "Jordan Lee", "admin@example.test", "admin", password)
    tech = add_user(db, "Priya Patel", "technician@example.test", "technician", password)
    employee = add_user(db, "Taylor Morgan", "employee@example.test", "employee", password)
    other = add_user(db, "Alex Chen", "alex@example.test", "employee", password)
    timestamp = now()
    assets = [
        Asset(tag="LT-1042", name="Latitude workstation", type="laptop", location="Admin office", status="deployed"),
        Asset(tag="PR-2008", name="Office network printer", type="printer", location="Main floor", status="maintenance"),
        Asset(tag="SW-3011", name="Managed access switch", type="network", location="Server room", status="deployed"),
        Asset(tag="MN-4002", name="27-inch display", type="monitor", location="Storage", status="available"),
    ]
    db.add_all(assets)
    db.flush()
    items = [
        ("VPN connection fails", "Connection drops when the user signs in to the corporate VPN.", "network", "urgent", "in_progress", employee, tech, 6),
        ("Network printer offline", "The main floor printer is not responding to print requests.", "hardware", "high", "open", other, None, 3),
        ("New employee account access", "Request access to the standard team applications before onboarding.", "access", "normal", "waiting", employee, admin, 10),
        ("Laptop battery drains quickly", "Battery runtime decreased after the last software update.", "hardware", "normal", "open", other, None, 15),
        ("Spreadsheet application crashes", "Application closes when opening a shared spreadsheet.", "software", "high", "in_progress", employee, tech, 7),
        ("Replace office display", "A spare monitor is needed for the desk relocation.", "hardware", "low", "resolved", other, tech, 26),
        ("Shared folder permission", "Request was approved and access is now available.", "access", "normal", "closed", employee, admin, 48),
        ("Software update request", "Install the approved browser update during the next maintenance window.", "software", "low", "open", employee, None, 1),
    ]
    for subject, description, category, priority, status, requester, assignee, hours in items:
        created = timestamp - hours * 3600
        ticket = Ticket(subject=subject, description=description, category=category, priority=priority, status=status,
                        requester_id=requester.id, assignee_id=assignee.id if assignee else None,
                        created_at=created, updated_at=created + 900, due_at=due_at(created, priority),
                        resolved_at=created+3600 if status in {"resolved", "closed"} else None)
        db.add(ticket)
        db.flush()
        audit(db, requester, "ticket", ticket.id, "created", "Opened ticket.")
        if assignee:
            db.add(Comment(ticket_id=ticket.id, author_id=assignee.id, body="Reviewed the request and recorded the next step.",
                           created_at=created + 900))
    db.add_all([
        Article(title="Troubleshoot a network printer", category="hardware", author_id=tech.id,
                body="Confirm that the printer is powered on. Verify the correct queue is selected. Check the local connection. Escalate if other users report the same issue."),
        Article(title="Request access to an application", category="access", author_id=admin.id,
                body="Identify the application and the required role. Include the business justification. Submit a ticket for review; never include a password in a ticket."),
        Article(title="Collect VPN troubleshooting details", category="network", author_id=tech.id,
                body="Record the error message and time of failure. Verify that the Internet connection is working. Do not capture credentials. Escalate with the documented symptoms."),
    ])
    print("Fictional demo data created. Local login: admin@example.test / deskops-demo-2026")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="seed explicitly fictional accounts and tickets in an empty database")
    parser.add_argument("--email")
    parser.add_argument("--name")
    args = parser.parse_args()
    engine = make_engine()
    Base.metadata.create_all(engine)
    try:
        with session_factory(engine)() as db:
            if args.demo:
                seed_demo(db)
            else:
                if not args.email or not args.name:
                    parser.error("provide --email and --name, or use --demo")
                password = getpass.getpass("New administrator password (12+ characters): ")
                if password != getpass.getpass("Confirm password: "):
                    parser.error("passwords do not match")
                if db.scalar(select(User.id).where(User.email == args.email.strip().lower())):
                    parser.error("account already exists")
                user = add_user(db, args.name, args.email, "admin", password)
                print(f"Administrator {user.email} created.")
            db.commit()
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
