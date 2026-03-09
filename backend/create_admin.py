"""
Create initial admin user
Run with: python create_admin.py
"""
import asyncio
from app.db.base import AsyncSessionLocal
from app.db.models import User
from app.core.security import get_password_hash


async def create_admin():
    async with AsyncSessionLocal() as db:
        # Check if admin already exists
        from sqlalchemy import select
        result = await db.execute(select(User).where(User.username == "admin"))
        existing = result.scalar_one_or_none()

        if existing:
            print("Admin user already exists!")
            print(f"Username: {existing.username}")
            print(f"Email: {existing.email}")
            return

        # Create admin user
        admin = User(
            email="admin@zeotap.com",
            username="admin",
            hashed_password=get_password_hash("admin123"),  # Change this password!
            full_name="Admin User",
            is_active=True,
            is_superuser=True
        )
        db.add(admin)
        await db.commit()

        print("✅ Admin user created successfully!")
        print("Username: admin")
        print("Password: admin123")
        print("Email: admin@zeotap.com")
        print("\n⚠️  Please change the password after first login!")


if __name__ == "__main__":
    asyncio.run(create_admin())
