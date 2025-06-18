"""Initial CRM models

Revision ID: 001
Revises: 
Create Date: 2025-01-18 01:40:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create countries table
    op.create_table('countries',
        sa.Column('code', sa.String(length=2), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('name_official', sa.String(length=255), nullable=True),
        sa.Column('region', sa.String(length=100), nullable=True),
        sa.Column('subregion', sa.String(length=100), nullable=True),
        sa.PrimaryKeyConstraint('code')
    )

    # Create tags table
    op.create_table('tags',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=True),
        sa.Column('description', sa.String(length=500), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )

    # Create collectors table
    op.create_table('collectors',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('country', sa.String(length=2), nullable=False),
        sa.Column('tags', postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column('legal_basis', sa.Enum('CONSENT', 'CONTRACT', 'LEGAL_OBLIGATION', 'VITAL_INTERESTS', 'PUBLIC_TASK', 'LEGITIMATE_INTERESTS', name='legalbasis'), nullable=False),
        sa.Column('source_url', sa.String(length=2048), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )

    # Create communications table
    op.create_table('communications',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('collector_id', sa.Integer(), nullable=False),
        sa.Column('channel', sa.Enum('EMAIL', 'PHONE', 'SMS', 'WHATSAPP', 'TELEGRAM', 'FACEBOOK', 'INSTAGRAM', 'LINKEDIN', 'TWITTER', 'FORUM', 'WEBSITE', 'AUCTION_PLATFORM', name='communicationchannel'), nullable=False),
        sa.Column('direction', sa.Enum('INBOUND', 'OUTBOUND', name='communicationdirection'), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('ts', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.Enum('PENDING', 'SENT', 'DELIVERED', 'READ', 'REPLIED', 'FAILED', 'BOUNCED', name='communicationstatus'), nullable=False),
        sa.Column('subject', sa.String(length=500), nullable=True),
        sa.Column('thread_id', sa.String(length=100), nullable=True),
        sa.Column('external_id', sa.String(length=100), nullable=True),
        sa.Column('extra_metadata', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['collector_id'], ['collectors.id'], ),
        sa.PrimaryKeyConstraint('id')
    )

    # Create platform_preferences table
    op.create_table('platform_preferences',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('collector_id', sa.Integer(), nullable=False),
        sa.Column('channel', sa.Enum('EMAIL', 'PHONE', 'SMS', 'WHATSAPP', 'TELEGRAM', 'FACEBOOK', 'INSTAGRAM', 'LINKEDIN', 'TWITTER', 'FORUM', 'WEBSITE', 'AUCTION_PLATFORM', name='communicationchannel'), nullable=False),
        sa.Column('handle', sa.String(length=255), nullable=False),
        sa.Column('consent_scope', sa.Enum('MARKETING', 'TRANSACTIONAL', 'ANALYTICS', 'PROFILING', 'ALL', name='consentscope'), nullable=False),
        sa.Column('is_primary', sa.Boolean(), nullable=False),
        sa.Column('is_verified', sa.Boolean(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('consent_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('consent_ip', sa.String(length=45), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['collector_id'], ['collectors.id'], ),
        sa.PrimaryKeyConstraint('id')
    )

    # Create lead_scores table
    op.create_table('lead_scores',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('collector_id', sa.Integer(), nullable=False),
        sa.Column('score', sa.Integer(), nullable=False),
        sa.Column('last_updated', sa.DateTime(timezone=True), nullable=False),
        sa.Column('engagement_score', sa.Integer(), nullable=True),
        sa.Column('recency_score', sa.Integer(), nullable=True),
        sa.Column('frequency_score', sa.Integer(), nullable=True),
        sa.Column('quality_score', sa.Integer(), nullable=True),
        sa.Column('calculation_method', sa.String(length=100), nullable=True),
        sa.Column('factors_json', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['collector_id'], ['collectors.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('collector_id')
    )

    # Create indexes for better performance
    op.create_index('ix_communications_collector_id', 'communications', ['collector_id'])
    op.create_index('ix_communications_ts', 'communications', ['ts'])
    op.create_index('ix_communications_status', 'communications', ['status'])
    op.create_index('ix_platform_preferences_collector_id', 'platform_preferences', ['collector_id'])
    op.create_index('ix_platform_preferences_channel', 'platform_preferences', ['channel'])
    op.create_index('ix_lead_scores_collector_id', 'lead_scores', ['collector_id'])
    op.create_index('ix_lead_scores_score', 'lead_scores', ['score'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('ix_lead_scores_score', table_name='lead_scores')
    op.drop_index('ix_lead_scores_collector_id', table_name='lead_scores')
    op.drop_index('ix_platform_preferences_channel', table_name='platform_preferences')
    op.drop_index('ix_platform_preferences_collector_id', table_name='platform_preferences')
    op.drop_index('ix_communications_status', table_name='communications')
    op.drop_index('ix_communications_ts', table_name='communications')
    op.drop_index('ix_communications_collector_id', table_name='communications')
    
    # Drop tables
    op.drop_table('lead_scores')
    op.drop_table('platform_preferences')
    op.drop_table('communications')
    op.drop_table('collectors')
    op.drop_table('tags')
    op.drop_table('countries')
    
    # Drop enums
    op.execute('DROP TYPE IF EXISTS consentscope')
    op.execute('DROP TYPE IF EXISTS communicationstatus')
    op.execute('DROP TYPE IF EXISTS communicationdirection')
    op.execute('DROP TYPE IF EXISTS communicationchannel')
    op.execute('DROP TYPE IF EXISTS legalbasis')

