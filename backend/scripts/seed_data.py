"""Seed database with sample template and user for testing.

Run after migrations: python -m scripts.seed_data

Requires: DATABASE_URL in environment (use sync URL or async - script uses async).

Demo user credentials: demo@radiology.local / demo123
"""

import asyncio
import os
import sys
import uuid

# Add backend to path so app can be imported
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select

from app.auth.password import hash_password
from app.database import AsyncSessionLocal
from app.models.template import Template
from app.models.user import User


SAMPLE_TEMPLATE_STRUCTURE = [
    {"name": "finding", "type": "text", "required": True},
    {"name": "impression", "type": "text", "required": False},
    {"name": "recommendation", "type": "text", "required": False},
]


async def seed() -> None:
    """Insert seed data if tables are empty."""
    async with AsyncSessionLocal() as session:
        # Check if we already have users
        result = await session.execute(select(User).limit(1))
        existing_user = result.scalar_one_or_none()

        if existing_user:
            print("Database already has data. Skipping seed.")
            return

        # Create a demo user (password: demo123)
        demo_user = User(
            id=uuid.uuid4(),
            email="demo@radiology.local",
            password_hash=hash_password("demo123"),
            name="Demo Radiologist",
            role="doctor",
        )
        session.add(demo_user)
        await session.flush()  # Get the user id

        # Create sample template
        template = Template(
            id=uuid.uuid4(),
            name="Standard CT Report",
            structure=SAMPLE_TEMPLATE_STRUCTURE,
            created_by=demo_user.id,
            is_active=True,
        )
        session.add(template)
        await session.commit()

        print("Seed data inserted:")
        print(f"  - User: {demo_user.email} (id: {demo_user.id}) - password: demo123")
        print(f"  - Template: {template.name} (id: {template.id})")


if __name__ == "__main__":
    asyncio.run(seed())
