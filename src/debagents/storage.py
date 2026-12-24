from contextlib import asynccontextmanager
from pathlib import Path

from langgraph.checkpoint.sqlite.aio import (
    AsyncSqliteSaver
)

from langgraph.checkpoint.serde.jsonplus import (
    JsonPlusSerializer
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
DATABASE_PATH = DATA_DIR / "debates.db"
EXPORT_DIR = PROJECT_ROOT / "exports"


ALLOWED_SCHEMA_TYPES = [
    ("debagents.schemas", "DebateArgument"),
    ("debagents.schemas", "DebateVerdict"),
    ("debagents.schemas", "ModeratorDecision"),
    ("debagents.schemas", "ClaimVerification"),
    ("debagents.schemas", "FactCheckReport"),
    ("debagents.schemas", "EvidenceReference"),
    ("debagents.schemas", "DebateEvaluation"),
    ("debagents.schemas", "QueryClassification"),
    ("debagents.schemas", "AtomicClaim"),
    ("debagents.schemas", "FactualDraft"),
    ("debagents.schemas", "FactualAnswer"),
]


def create_serializer():

    return JsonPlusSerializer(
        allowed_msgpack_modules=ALLOWED_SCHEMA_TYPES
    )


@asynccontextmanager
async def open_checkpointer(
    database_path: Path = DATABASE_PATH
):

    database_path = Path(database_path)

    database_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    async with AsyncSqliteSaver.from_conn_string(
        str(database_path)
    ) as checkpointer:

        checkpointer.serde = create_serializer()

        await checkpointer.setup()

        yield checkpointer
