from typing import Iterable

from src.domain.chats.chats import Chat
from src.domain.chats.chats import Message
from src.mapping.chats import MessagesTable
from src.repositories.errors import InstanceAlreadyExistsError
from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.message import MessageSchema


class MessagesMigrationHandler(BaseMigrationHandler):
    def startup(self, total: int) -> None:
        self.logger.info(f'Migrating {total} messages')

    def process_data(self, data: Iterable[MessageSchema]) -> None:
        for row in data:
            try:
                self.check_unique_sid(Message, MessagesTable, row.sid)
            except InstanceAlreadyExistsError:
                self.logger.debug(f'Message with SID `{row.sid}` already exists. Skipping')
                continue
            chat_id = Chat.get_chat_id([row.message_from.id, row.message_to.id])
            chat = self.session.get(Chat, chat_id)

            if not chat:
                chat = Chat([row.message_from, row.message_to])
                try:
                    self.session.add(chat)
                    self.session.commit()
                except Exception as e:
                    self.logger.warning(f"Exception occurred during committing session: {e}")
                    self.session.rollback()
                    continue
            message = chat.send_message(row.message_from, row.message)
            message.datetime = row.date_sent
            message.sid = row.sid
            message.is_read = row.is_read
