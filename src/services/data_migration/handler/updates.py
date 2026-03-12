from typing import Any
from typing import Iterable

from src.domain.enums import ObserverEvent
from src.domain.enums import VisibilityType
from src.domain.feed.feed import PostUpdate
from src.mapping.feed import UpdatesTable
from src.repositories.errors import InstanceAlreadyExistsError
from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.update import UserUpdateSchema
from src.value_object.value_object import FeedItemText


class UserUpdatesMigrationHandler(BaseMigrationHandler):
    CONCURRENCY_LEVEL = 1

    def startup(self, items_total: int) -> None:
        self.logger.info(f'Importing {items_total} user updates \n')

    def process_data(self, data: Iterable[UserUpdateSchema]) -> None:
        updates = []
        events: list[tuple[ObserverEvent, Any, dict]] = []
        for schema in data:
            try:
                try:
                    self.check_unique_sid(PostUpdate, UpdatesTable, schema.sid)
                except InstanceAlreadyExistsError:
                    self.logger.debug(f'Update with SID `{schema.sid}` already exists. Skipping')
                    continue
                update = PostUpdate(
                    user=schema.user,
                    file=schema.file,
                    text=FeedItemText(schema.text),
                    video=schema.video,
                    video_description=schema.video_description,
                    visibility=VisibilityType.PUBLIC,
                )
                update.date_created = schema.date_created
                update.sid = schema.sid
                events.append((ObserverEvent.UPDATE_CREATED, update, {}))
                for like in schema.likes:
                    pasted_like = update.toggle_like(like)
                    events.append((ObserverEvent.LIKE_TOGGLED, update, {'like': pasted_like}))
                for comment in schema.comments:
                    pasted_comment = update.add_comment(comment.user, FeedItemText(comment.comment), None)
                    pasted_comment.date_created = comment.date_created
                    events.append((ObserverEvent.RESOURCE_COMMENTED, update, {'comment': pasted_comment}))

                updates.append(update)
            except ValueError as e:
                self.logger.debug(e)
        try:
            self.session.add_all(updates)
            for event in events:
                self.observer.notify(event[0], event[1], **event[2])
            self.session.commit()
        except Exception as e:
            self.logger.warning(f"Exception occurred during committing session: {e}")
            self.session.rollback()
