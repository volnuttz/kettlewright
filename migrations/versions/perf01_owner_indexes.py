"""Indexes for the lookups almost every page makes: a user's characters and parties, and the map
points an article is on. Without them SQLite reads the whole table (every character's sheet) each time.
"""
from alembic import op

revision = 'perf01'
down_revision = '667a01'
branch_labels = None
depends_on = None

INDEXES = (
    ('ix_characters_owner', 'characters', 'owner'),
    ('ix_parties_owner', 'parties', 'owner'),
    ('ix_map_nodes_entry_id', 'map_nodes', 'entry_id'),
    ('ix_map_nodes_nested_map_id', 'map_nodes', 'nested_map_id'),
)


def upgrade():
    for name, table, column in INDEXES:
        op.create_index(name, table, [column])


def downgrade():
    for name, table, _column in reversed(INDEXES):
        op.drop_index(name, table_name=table)
