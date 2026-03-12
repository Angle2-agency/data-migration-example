import argparse
from copy import copy

from sqlalchemy import create_engine

from src.api.application import container
from src.services.data_migration.data.companies.source import CompaniesSource
from src.services.data_migration.data.connections.source import UserConnectionsSource
from src.services.data_migration.data.events import EventsSource
from src.services.data_migration.data.followers.source import UserFollowersSource
from src.services.data_migration.data.images import ImagesSource
from src.services.data_migration.data.jobs.source import JobsSource
from src.services.data_migration.data.media.source import MediaSource
from src.services.data_migration.data.messages.source import MessagesSource
from src.services.data_migration.data.news.source import NewsSource
from src.services.data_migration.data.saved_search.companies import CompaniesSavedSearchSource
from src.services.data_migration.data.saved_search.jobs import JobsSavedSearchSource
from src.services.data_migration.data.saved_search.users import UsersSavedSearchSource
from src.services.data_migration.data.updates.source import UserUpdatesSource
from src.services.data_migration.data.users.source import UsersSource
from src.services.data_migration.data.users.summary_source import UserSummarySource
from src.services.data_migration.handler.companies import CompaniesMigrationHandler
from src.services.data_migration.handler.connections import UserConnectionsMigrationHandler
from src.services.data_migration.handler.events import EventsMigrationHandler
from src.services.data_migration.handler.followers import UserFollowersMigrationHandler
from src.services.data_migration.handler.images import ImagesMigrationHandler
from src.services.data_migration.handler.jobs import JobMigrationHandler
from src.services.data_migration.handler.media import MediaMigrationHandler
from src.services.data_migration.handler.messages import MessagesMigrationHandler
from src.services.data_migration.handler.news import NewsMigrationHandler
from src.services.data_migration.handler.saved_searches import SavedSearchesMigrationHandler
from src.services.data_migration.handler.updates import UserUpdatesMigrationHandler
from src.services.data_migration.handler.users import UserMigrationHandler
from src.services.data_migration.handler.users import UserSummaryLocationMigrationHandler
from src.services.logger import logger

migrations = {
    'users': {'source': UsersSource, 'handler': UserMigrationHandler},
    'companies': {'source': CompaniesSource, 'handler': CompaniesMigrationHandler},
    'media': {'source': MediaSource, 'handler': MediaMigrationHandler},
    'updates': {'source': UserUpdatesSource, 'handler': UserUpdatesMigrationHandler},
    'jobs': {'source': JobsSource, 'handler': JobMigrationHandler},
    'connections': {'source': UserConnectionsSource, 'handler': UserConnectionsMigrationHandler},
    'followers': {'source': UserFollowersSource, 'handler': UserFollowersMigrationHandler},
    'messages': {'source': MessagesSource, 'handler': MessagesMigrationHandler},
    'news': {'source': NewsSource, 'handler': NewsMigrationHandler},
    'images': {'source': ImagesSource, 'handler': ImagesMigrationHandler},
    'events': {'source': EventsSource, 'handler': EventsMigrationHandler},
    'user_summary_location': {'source': UserSummarySource, 'handler': UserSummaryLocationMigrationHandler},
    'job_saved_search': {'source': JobsSavedSearchSource, 'handler': SavedSearchesMigrationHandler},
    'companies_saved_search': {'source': CompaniesSavedSearchSource, 'handler': SavedSearchesMigrationHandler},
    'users_saved_search': {'source': UsersSavedSearchSource, 'handler': SavedSearchesMigrationHandler},
}

DSN = "connection_dsn"

if __name__ == '__main__':
    arguments = argparse.ArgumentParser(description='Migrate legacy data')
    arguments.add_argument('--concurrency', default=8, type=int, help='Concurrency level')
    arguments.add_argument('--chunk-size', default=200, type=int, help='Chunk size to process in one thread')
    arguments.add_argument(
        '--sources', default='all', type=str,
        help='Comma separated list of sources to migrate. all to migrate all of them'
    )
    arguments.add_argument(
        '--log-level', default='INFO', type=str, help='Logger level'
    )

    args = arguments.parse_args()
    migrations_to_run = copy(migrations)
    if args.sources != 'all':
        sources = [a.strip() for a in args.sources.split(',')]
        for source in migrations.keys():
            if source not in sources:
                del migrations_to_run[source]

    connection_pool = create_engine(DSN, pool_size=20)
    logger.setLevel(args.log_level.upper())
    container.init_resources()
    for migration in migrations_to_run.values():
        source = migration['source'](
            current_session=container.sqlalchemy_session(),
            logger=logger,
            connection_pool=connection_pool,
        )
        handler = migration['handler'](
            source=source,
            activity_log_handler=container.event_handlers.activity_log_handler(),
            time_parser_service=container.services.time_parser(),
            indexing_service=container.services.indexing_service(),
            observer=container.services.observer(),
            sqlalchemy_session=container.sqlalchemy_session(),
            security_context=container.security_context(),
        )
        handler.CHUNK_SIZE = args.chunk_size
        handler.CONCURRENCY_LEVEL = args.concurrency
        if any(
                [
                    isinstance(handler, UserConnectionsMigrationHandler),
                    isinstance(handler, UserUpdatesMigrationHandler),
                    isinstance(handler, UserFollowersMigrationHandler),
                ]
        ):
            handler.CONCURRENCY_LEVEL = 1
        handler.handle()
