"""ORM models package.

Importing every model module here ensures they are registered on
`Base.metadata` before `Database.create_all()` runs, regardless of
import order elsewhere in the app.
"""

from app.database.models.associations import word_tags
from app.database.models.category import Category
from app.database.models.review import ReviewLog, ReviewState
from app.database.models.sense import WordRelation, WordSense
from app.database.models.tag import Tag
from app.database.models.word import Word

__all__ = [
    "Category",
    "ReviewLog",
    "ReviewState",
    "Tag",
    "Word",
    "WordRelation",
    "WordSense",
    "word_tags",
]
