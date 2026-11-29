"""Maintain Bengali-aware search index when SQLite includes FTS5."""

from alembic import op
from sqlalchemy.exc import OperationalError

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Frozen names for the initial search dictionary; this is schema history.
CATEGORIES = (
    ("latest", "সর্বশেষ"),
    ("bangladesh", "বাংলাদেশ"),
    ("politics", "রাজনীতি"),
    ("international", "আন্তর্জাতিক"),
    ("economy", "অর্থনীতি"),
    ("sports", "খেলাধুলা"),
    ("technology", "প্রযুক্তি"),
    ("entertainment", "বিনোদন"),
    ("health", "স্বাস্থ্য"),
    ("education", "শিক্ষা"),
    ("science", "বিজ্ঞান"),
    ("opinion", "মতামত"),
)
CATEGORY_SQL = (
    "a.category || ' ' || CASE a.category "
    + " ".join(f"WHEN '{slug}' THEN '{bn}'" for slug, bn in CATEGORIES)
    + " ELSE '' END"
)
SELECT_VALUES = f"SELECT a.id, a.title, a.excerpt, {CATEGORY_SQL}, s.name_bn || ' ' || s.name_en FROM articles a JOIN sources s ON s.id=a.source_id"
INSERT = "INSERT INTO articles_fts(rowid, title, excerpt, category, publisher) " + SELECT_VALUES


def upgrade():
    try:
        op.execute("""CREATE VIRTUAL TABLE articles_fts USING fts5(
            title, excerpt, category, publisher,
            tokenize="unicode61 remove_diacritics 0 categories 'L* N* Co Mn Mc Me'",
            prefix='2 3')""")
    except OperationalError as exc:
        if "no such module: fts5" not in str(exc.orig).lower():
            raise
        return
    op.execute(INSERT)
    op.execute(
        f"CREATE TRIGGER articles_fts_ai AFTER INSERT ON articles BEGIN {INSERT} WHERE a.id=new.id; END"
    )
    op.execute(
        "CREATE TRIGGER articles_fts_ad AFTER DELETE ON articles BEGIN DELETE FROM articles_fts WHERE rowid=old.id; END"
    )
    op.execute(
        f"CREATE TRIGGER articles_fts_au AFTER UPDATE ON articles BEGIN DELETE FROM articles_fts WHERE rowid=old.id; {INSERT} WHERE a.id=new.id; END"
    )
    op.execute(
        f"CREATE TRIGGER sources_fts_au AFTER UPDATE OF name_bn, name_en ON sources WHEN old.name_bn != new.name_bn OR old.name_en != new.name_en BEGIN DELETE FROM articles_fts WHERE rowid IN (SELECT id FROM articles WHERE source_id=new.id); {INSERT} WHERE a.source_id=new.id; END"
    )


def downgrade():
    for name in ("articles_fts_ai", "articles_fts_ad", "articles_fts_au", "sources_fts_au"):
        op.execute(f"DROP TRIGGER IF EXISTS {name}")
    op.execute("DROP TABLE IF EXISTS articles_fts")
