import re
from logging import Logger
from typing import Any
from typing import Iterable

from sqlalchemy import Connection
from sqlalchemy import Row
from sqlalchemy import select
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.domain.users.users import User
from src.mapping.user import UsersTable
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.schemas.update import UserUpdateCommentSchema
from src.services.data_migration.schemas.update import UserUpdateSchema


class UserUpdatesChunkWorker:
    IMAGE_PREFIX = 'private_url'

    def __init__(self, connection: Connection, session: Session, logger: Logger):
        self.connection = connection
        self.session = session
        self.logger = logger
        self.post_ids: set[int] = set()
        self.user_ids: set[int] = set()
        self.likes: dict[int, list[Any]] = dict()
        self.comments: dict[int, Any] = dict()
        self.users: dict[int, User] = dict()

    @staticmethod
    def __build_message(post: Row) -> str:
        message = post.Message
        if message and post.Links:
            link_pattern = r'<a href="[^"]*">.*?</a>'
            message = re.sub(link_pattern, '<br>' + post.Links, message)
        message = message.replace("\x00", "\uFFFD")
        return message

    def process(self, chunk_size: int, offset: int) -> Iterable[UserUpdateSchema]:
        posts = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        self.post_ids = {post.Id for post in posts}
        self.user_ids = {post.UserId for post in posts}

        self.likes = self.__collect_likes()
        self.comments = self.__collect_comments()
        self.users = self.__collect_users()

        post_schemas = []
        for post in posts:
            try:
                user = self.users[post.UserId]
            except KeyError:
                self.logger.debug(f'User {post.UserId} has not been found')
                continue
            post_schemas.append(
                UserUpdateSchema(
                    user=user,
                    sid=f'upd-{post.Id}',
                    file=f'{self.IMAGE_PREFIX}/{post.Image}' if post.Image else None,
                    text=self.__build_message(post),
                    video=post.Videos,
                    video_description='',
                    likes=self.__build_post_likes_collection(post.Id),
                    comments=self.__build_post_comments_collection(post.Id),
                    date_created=post.CreatedDate
                )
            )
        return post_schemas

    def __collect_likes(self) -> dict[int, list]:
        likes = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        self.user_ids.update([like.UserId for like in likes])
        likes_by_post: dict[int, list[Any]] = dict()
        for like in likes:
            if like.PostId not in likes_by_post:
                likes_by_post[like.PostId] = []
            likes_by_post[like.PostId].append(like)
        return likes_by_post

    def __collect_comments(self) -> dict[int, list]:
        comments = list(
            self.connection.execute(
                text(
                    f"database query stripped"
                )
            ).fetchall()
        )
        self.user_ids.update([comment.UserId for comment in comments])
        comments_by_post: dict[int, list[Any]] = dict()
        for comment in comments:
            if comment.PostId not in comments_by_post:
                comments_by_post[comment.PostId] = []
            comments_by_post[comment.PostId].append(comment)
        return comments_by_post

    def __collect_users(self) -> dict[int, User]:
        legacy_users = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        legacy_users_reverse_mapping = dict([(email.lower(), i) for i, email in legacy_users])

        users = self.session.execute(
            select(User).where(UsersTable.c.email.in_(legacy_users_reverse_mapping.keys()))
        ).scalars()
        return dict([(legacy_users_reverse_mapping[user.email], user) for user in users])

    @staticmethod
    def __id_string_sequence(collection: set) -> str:
        return ','.join([f'{i}' for i in collection])

    def __build_post_likes_collection(self, post_id: int) -> list[User]:
        if post_id not in self.likes:
            return []
        post_likes = []
        for like in self.likes[post_id]:
            try:
                post_likes.append(self.users[like.UserId])
            except KeyError:
                self.logger.debug(f'User {like.UserId} has not been found')
                continue
        return post_likes

    def __build_post_comments_collection(self, post_id: int) -> list[UserUpdateCommentSchema]:
        if post_id not in self.comments:
            return []
        post_comments = []
        for comment in self.comments[post_id]:
            try:
                post_comments.append(
                    UserUpdateCommentSchema(
                        user=self.users[comment.UserId],
                        comment=comment.Comment,
                        date_created=comment.CreateDate
                    )
                )
            except KeyError:
                self.logger.debug(f'User {comment.UserId} has not been found')
                continue
        return post_comments


class UserUpdatesSource(AbstractDataSource):
    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[UserUpdateSchema]:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return UserUpdatesChunkWorker(connection, self.current_session, self.logger).process(chunk_size, offset)

    def shape(self) -> int:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return connection.execute(text("database query stripped")).scalar_one()
