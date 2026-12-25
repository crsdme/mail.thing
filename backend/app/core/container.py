from pathlib import Path

from app.core.config import settings
from app.core.database import Database
from app.infrastructure.parsers.registry import ParserRegistry, parser_registry
from app.infrastructure.repositories.address_book_repository import AddressBookRepository
from app.infrastructure.repositories.customer_repository import CustomerRepository
from app.infrastructure.repositories.domain_rule_repository import DomainRuleRepository
from app.infrastructure.repositories.file_repository import FileRepository
from app.infrastructure.repositories.segment_repository import SegmentRepository
from app.infrastructure.repositories.settings_repository import SettingsRepository
from app.infrastructure.storage import FileStorage
from app.services.address_book_service import AddressBookService
from app.services.backup_service import BackupService
from app.services.customer_service import CustomerService
from app.services.domain_rule_service import DomainRuleService
from app.services.filter_builder import FilterBuilder
from app.services.import_service import ImportService
from app.services.segment_service import SegmentService
from app.services.sendpulse_service import SendPulseService
from app.services.stats_service import StatsService


class Container:
    """Simple composition root wiring infrastructure, repositories, and services."""

    def __init__(self, db_path: Path | None = None, uploads_dir: Path | None = None) -> None:
        settings.ensure_dirs()
        self.db = Database(db_path or settings.db_path)
        self.db.init_schema()

        self.storage = FileStorage(uploads_dir or settings.uploads_dir)
        self.parsers: ParserRegistry = parser_registry

        self.file_repo = FileRepository()
        self.customer_repo = CustomerRepository()
        self.segment_repo = SegmentRepository()
        self.address_book_repo = AddressBookRepository()
        self.settings_repo = SettingsRepository()
        self.domain_rule_repo = DomainRuleRepository()

        self.domain_rule_service = DomainRuleService(
            db=self.db,
            domain_repo=self.domain_rule_repo,
            settings_repo=self.settings_repo,
        )
        self.filter_builder = FilterBuilder(
            domain_rules_provider=self.domain_rule_service.get_mode_and_rules
        )

        self.import_service = ImportService(
            db=self.db,
            storage=self.storage,
            parsers=self.parsers,
            file_repo=self.file_repo,
            customer_repo=self.customer_repo,
        )
        self.customer_service = CustomerService(
            db=self.db,
            customer_repo=self.customer_repo,
            filter_builder=self.filter_builder,
        )
        self.segment_service = SegmentService(
            db=self.db,
            segment_repo=self.segment_repo,
            customer_repo=self.customer_repo,
            filter_builder=self.filter_builder,
        )
        self.address_book_service = AddressBookService(
            db=self.db,
            book_repo=self.address_book_repo,
            segment_repo=self.segment_repo,
            filter_builder=self.filter_builder,
        )
        self.stats_service = StatsService(
            db=self.db,
            customer_repo=self.customer_repo,
            domain_rule_service=self.domain_rule_service,
        )
        self.sendpulse_service = SendPulseService(
            db=self.db,
            settings_repo=self.settings_repo,
            customer_repo=self.customer_repo,
            book_repo=self.address_book_repo,
            filter_builder=self.filter_builder,
        )
        self.backup_service = BackupService(db=self.db)


container = Container()
