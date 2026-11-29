"""formulaire d'instruction

Dossier : vérifications saisies par l'agent de crédit (BIC, dettes, terrain, garantie),
avec les éléments calculés au moment de l'enregistrement. Vide pour les dossiers antérieurs.

Revision ID: e5a9c3b7d1f4
Revises: d4b8e1f2a7c9
Create Date: 2026-11-29 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'e5a9c3b7d1f4'
down_revision: Union[str, Sequence[str], None] = 'd4b8e1f2a7c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('demande_credit', sa.Column('instruction', postgresql.JSONB(), nullable=True), schema='ops')


def downgrade() -> None:
    op.drop_column('demande_credit', 'instruction', schema='ops')
