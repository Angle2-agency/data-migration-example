from typing import Iterable

from src.domain.enums import VisibilityType
from src.domain.feed.feed import PostNews
from src.domain.industries.industries import Industry
from src.mapping.feed import NewsTable
from src.mapping.industries import IndustryTable
from src.repositories.errors import InstanceAlreadyExistsError
from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.news import NewsSchema
from src.value_object.value_object import FeedItemText
from src.value_object.value_object import NewsTitle


class NewsMigrationHandler(BaseMigrationHandler):
    CHUNK_SIZE = 500

    def startup(self, total: int) -> None:
        self.logger.info(f'Importing {total} news \n')

    def process_data(self, data: Iterable[NewsSchema]) -> None:
        news: list[PostNews] = []

        for schema in data:
            try:
                try:
                    self.check_unique_sid(PostNews, NewsTable, schema.sid)
                except InstanceAlreadyExistsError:
                    self.logger.debug(f'News with SID `{schema.sid}` already exists. Skipping')
                    continue
                news_item = PostNews(
                    user=schema.user,
                    title=NewsTitle(schema.title, skip_regex_validation=True),
                    file=schema.file or '',
                    text=FeedItemText(schema.text or '-'),
                    visibility=VisibilityType.PUBLIC,
                    industries=[],
                    news_type=schema.news_type,
                    time_to_read=self.time_parser_service.get_time_of_text(schema.text or '-'),
                )
            except ValueError as e:
                self.logger.debug(f'Failed to create news: {e}')
                continue
            news_item.sid = schema.sid
            news_item.status = schema.status
            news_item.date_created = schema.date_created
            news_item.date_updated = schema.date_updated
            industries = self.session.query(Industry).filter(IndustryTable.c.id.in_(schema.industries)).all()
            news_item.industries = industries
            news.append(news_item)
        try:
            self.session.add_all(news)
            self.session.commit()
        except Exception as e:
            self.logger.warning(f"Exception occurred during committing session: {e}")
            self.session.rollback()
