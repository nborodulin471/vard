from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.db import SessionLocal
from app.models import (
    Cell,
    CellExecutionStatus,
    CellLanguage,
    CellType,
    Notebook,
    NotebookMember,
    NotebookRole,
    Project,
    User,
)


@dataclass(frozen=True, slots=True)
class DemoSeedConfig:
    enabled: bool
    owner_email: str
    owner_name: str
    owner_password: str
    editor_email: str
    editor_name: str
    editor_password: str
    project_name: str
    project_description: str
    notebook_title: str


DEMO_SALES_ROWS: Final[list[dict[str, object]]] = [
    {"sale_date": "2026-01-03", "region": "North", "category": "Hardware", "amount": Decimal("120.50")},
    {"sale_date": "2026-01-11", "region": "North", "category": "Software", "amount": Decimal("180.00")},
    {"sale_date": "2026-01-20", "region": "West", "category": "Hardware", "amount": Decimal("95.00")},
    {"sale_date": "2026-02-02", "region": "West", "category": "Services", "amount": Decimal("220.00")},
    {"sale_date": "2026-02-08", "region": "South", "category": "Hardware", "amount": Decimal("140.75")},
    {"sale_date": "2026-02-15", "region": "South", "category": "Software", "amount": Decimal("165.20")},
    {"sale_date": "2026-02-24", "region": "East", "category": "Services", "amount": Decimal("210.10")},
    {"sale_date": "2026-03-01", "region": "East", "category": "Hardware", "amount": Decimal("155.00")},
    {"sale_date": "2026-03-06", "region": "North", "category": "Services", "amount": Decimal("199.99")},
    {"sale_date": "2026-03-10", "region": "West", "category": "Software", "amount": Decimal("130.30")},
    {"sale_date": "2026-03-14", "region": "South", "category": "Services", "amount": Decimal("175.00")},
    {"sale_date": "2026-03-18", "region": "East", "category": "Software", "amount": Decimal("205.45")},
]


def _read_bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _read_config() -> DemoSeedConfig:
    return DemoSeedConfig(
        enabled=_read_bool_env("DEMO_SEED_ENABLED", True),
        owner_email=os.getenv("DEMO_OWNER_EMAIL", "demo@vard.local"),
        owner_name=os.getenv("DEMO_OWNER_NAME", "Demo Owner"),
        owner_password=os.getenv("DEMO_OWNER_PASSWORD", "DemoPass123!"),
        editor_email=os.getenv("DEMO_EDITOR_EMAIL", "editor@vard.local"),
        editor_name=os.getenv("DEMO_EDITOR_NAME", "Demo Editor"),
        editor_password=os.getenv("DEMO_EDITOR_PASSWORD", "DemoPass123!"),
        project_name=os.getenv("DEMO_PROJECT_NAME", "Diploma Demo: Collaborative Analytics IDE"),
        project_description=os.getenv(
            "DEMO_PROJECT_DESCRIPTION",
            "Preloaded dataset and notebook for live diploma defense.",
        ),
        notebook_title=os.getenv("DEMO_NOTEBOOK_TITLE", "MVP Defense Walkthrough"),
    )


async def _ensure_user(db: AsyncSession, email: str, name: str, password: str) -> User:
    normalized_email = email.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        user = User(
            email=normalized_email,
            name=name.strip(),
            password_hash=hash_password(password),
        )
        db.add(user)
        await db.flush()
        return user

    user.name = name.strip()
    # Keep demo credentials stable between restarts even if password changed manually.
    if not verify_password(password, user.password_hash):
        user.password_hash = hash_password(password)
    return user


async def _ensure_project(db: AsyncSession, owner_id: int, name: str, description: str) -> Project:
    project = await db.scalar(
        select(Project).where(Project.owner_id == owner_id, Project.name == name).limit(1)
    )
    if project is None:
        project = Project(owner_id=owner_id, name=name, description=description)
        db.add(project)
        await db.flush()
        return project

    project.description = description
    return project


async def _ensure_notebook(db: AsyncSession, project_id: int, title: str) -> Notebook:
    notebook = await db.scalar(
        select(Notebook).where(Notebook.project_id == project_id, Notebook.title == title).limit(1)
    )
    if notebook is None:
        notebook = Notebook(project_id=project_id, title=title)
        db.add(notebook)
        await db.flush()
        return notebook
    return notebook


async def _ensure_notebook_member(db: AsyncSession, notebook_id: int, user_id: int, role: NotebookRole) -> None:
    member = await db.scalar(
        select(NotebookMember).where(
            NotebookMember.notebook_id == notebook_id,
            NotebookMember.user_id == user_id,
        )
    )
    if member is None:
        db.add(NotebookMember(notebook_id=notebook_id, user_id=user_id, role=role))
        return

    member.role = role


async def _reset_demo_cells(db: AsyncSession, notebook_id: int) -> None:
    # Deterministic reset keeps demo scenario reproducible on each restart.
    await db.execute(delete(Cell).where(Cell.notebook_id == notebook_id))

    markdown_source = (
        "# MVP Defense Notebook\n\n"
        "This notebook is preloaded for diploma demo.\n\n"
        "1. Run Python cell\n"
        "2. Run SQL cell\n"
        "3. Run R cell\n"
        "4. Open second browser tab/window for realtime collaboration\n"
        "5. Request AI suggestion and apply it to selected cell\n"
    )

    python_source = (
        "import statistics\n\n"
        "sales = [120, 180, 160, 210, 190]\n"
        "print('Mean amount:', round(statistics.mean(sales), 2))\n"
        "print('Min/Max:', min(sales), max(sales))\n\n"
        "[\n"
        "    {'month': 'Jan', 'amount': 120},\n"
        "    {'month': 'Feb', 'amount': 180},\n"
        "    {'month': 'Mar', 'amount': 160},\n"
        "    {'month': 'Apr', 'amount': 210},\n"
        "    {'month': 'May', 'amount': 190},\n"
        "]\n"
    )

    sql_source = (
        "SELECT\n"
        "    region,\n"
        "    category,\n"
        "    SUM(amount) AS total_amount\n"
        "FROM public.demo_sales\n"
        "GROUP BY region, category\n"
        "ORDER BY total_amount DESC\n"
        "LIMIT 20;\n"
    )

    r_source = (
        "values <- c(120, 180, 160, 210, 190)\n"
        "cat('Mean amount:', mean(values), '\\n')\n"
        "cat('Standard deviation:', sd(values), '\\n')\n"
    )

    db.add_all(
        [
            Cell(
                notebook_id=notebook_id,
                order_index=0,
                type=CellType.MARKDOWN,
                language=CellLanguage.MARKDOWN,
                source=markdown_source,
                output=None,
                execution_status=CellExecutionStatus.IDLE,
            ),
            Cell(
                notebook_id=notebook_id,
                order_index=1,
                type=CellType.CODE,
                language=CellLanguage.PYTHON,
                source=python_source,
                output=None,
                execution_status=CellExecutionStatus.IDLE,
            ),
            Cell(
                notebook_id=notebook_id,
                order_index=2,
                type=CellType.CODE,
                language=CellLanguage.SQL,
                source=sql_source,
                output=None,
                execution_status=CellExecutionStatus.IDLE,
            ),
            Cell(
                notebook_id=notebook_id,
                order_index=3,
                type=CellType.CODE,
                language=CellLanguage.R,
                source=r_source,
                output=None,
                execution_status=CellExecutionStatus.IDLE,
            ),
        ]
    )


async def _seed_demo_sql_dataset(db: AsyncSession) -> None:
    await db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS public.demo_sales (
                id BIGSERIAL PRIMARY KEY,
                sale_date DATE NOT NULL,
                region VARCHAR(32) NOT NULL,
                category VARCHAR(32) NOT NULL,
                amount NUMERIC(12, 2) NOT NULL
            )
            """
        )
    )

    # Full refresh guarantees stable SQL query output during repeated live demos.
    await db.execute(text("TRUNCATE TABLE public.demo_sales RESTART IDENTITY"))
    await db.execute(
        text(
            """
            INSERT INTO public.demo_sales (sale_date, region, category, amount)
            VALUES (:sale_date, :region, :category, :amount)
            """
        ),
        DEMO_SALES_ROWS,
    )


async def seed_demo_data() -> None:
    config = _read_config()
    if not config.enabled:
        print("[demo-seed] skipped (DEMO_SEED_ENABLED=false)")
        return

    async with SessionLocal() as db:
        try:
            owner = await _ensure_user(
                db,
                email=config.owner_email,
                name=config.owner_name,
                password=config.owner_password,
            )
            editor = await _ensure_user(
                db,
                email=config.editor_email,
                name=config.editor_name,
                password=config.editor_password,
            )
            project = await _ensure_project(
                db,
                owner_id=owner.id,
                name=config.project_name,
                description=config.project_description,
            )
            notebook = await _ensure_notebook(db, project_id=project.id, title=config.notebook_title)

            await _ensure_notebook_member(db, notebook.id, owner.id, NotebookRole.OWNER)
            await _ensure_notebook_member(db, notebook.id, editor.id, NotebookRole.EDITOR)

            await _reset_demo_cells(db, notebook.id)
            await _seed_demo_sql_dataset(db)

            await db.commit()
        except Exception:
            await db.rollback()
            raise

    print(f"[demo-seed] ready: owner={config.owner_email}, editor={config.editor_email}")


def main() -> None:
    asyncio.run(seed_demo_data())


if __name__ == "__main__":
    main()

