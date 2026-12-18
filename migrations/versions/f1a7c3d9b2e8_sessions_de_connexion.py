"""sessions de connexion

Traçabilité des accès : une ligne par connexion réussie (heure de connexion, dernière activité,
heure de déconnexion, adresse IP et navigateur).

Revision ID: f1a7c3d9b2e8
Revises: e5a9c3b7d1f4
Create Date: 2026-12-18 20:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f1a7c3d9b2e8'
down_revision: Union[str, Sequence[str], None] = 'e5a9c3b7d1f4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'session_connexion',
        sa.Column('id', sa.BigInteger(), primary_key=True),
        sa.Column('utilisateur_id', sa.Integer(), sa.ForeignKey('ops.utilisateur.id'), nullable=False),
        sa.Column('debut', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expire_le', sa.DateTime(timezone=True), nullable=False),
        sa.Column('derniere_activite', sa.DateTime(timezone=True), nullable=False),
        sa.Column('fin', sa.DateTime(timezone=True), nullable=True),
        sa.Column('adresse_ip', sa.String(45), nullable=True),
        sa.Column('navigateur', sa.String(255), nullable=True),
        schema='audit',
    )
    op.create_index('ix_session_connexion_debut', 'session_connexion', ['debut'], schema='audit')
    op.create_index('ix_session_connexion_utilisateur', 'session_connexion', ['utilisateur_id', 'debut'],
                    schema='audit')


def downgrade() -> None:
    op.drop_index('ix_session_connexion_utilisateur', table_name='session_connexion', schema='audit')
    op.drop_index('ix_session_connexion_debut', table_name='session_connexion', schema='audit')
    op.drop_table('session_connexion', schema='audit')
