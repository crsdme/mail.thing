from typing import Any, Literal
from pydantic import BaseModel, Field


class FilterConditionSchema(BaseModel):
    field: str
    operator: str
    value: Any = None


class FilterGroupSchema(BaseModel):
    match: Literal["AND", "OR"] = "AND"
    conditions: list[FilterConditionSchema] = Field(default_factory=list)


class ExecuteImportRequest(BaseModel):
    column_mapping: dict[str, str]
    encoding: str | None = None
    delimiter: str | None = None
    update_mode: Literal["update_changed", "fill_empty"] = "update_changed"
    default_rating: int | None = Field(default=None, ge=0, le=5)
    default_tags: list[str] = Field(default_factory=list)
    reset_default_tags: bool = False


class CustomerQueryRequest(BaseModel):
    search: str | None = None
    filter_rules: FilterGroupSchema | None = None
    address_book_id: int | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=500)
    sort_by: str = "id"
    sort_dir: Literal["asc", "desc"] = "desc"


class CustomerExportRequest(BaseModel):
    format: Literal["csv", "txt"] = "csv"
    search: str | None = None
    filter_rules: FilterGroupSchema | None = None
    address_book_id: int | None = None


class DeleteCustomersRequest(BaseModel):
    customer_ids: list[int] = Field(min_length=1)


class DeleteCustomersByFilterRequest(BaseModel):
    search: str | None = None
    filter_rules: FilterGroupSchema | None = None
    address_book_id: int | None = None


class BulkUpdateTagsRequest(BaseModel):
    add_tags: list[str] = Field(default_factory=list)
    remove_tags: list[str] = Field(default_factory=list)
    customer_ids: list[int] | None = None
    search: str | None = None
    filter_rules: FilterGroupSchema | None = None


class SegmentUpsertRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    filter_rules: FilterGroupSchema


class AddressBookUpsertRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)


class AddressBookAddByIdsRequest(BaseModel):
    customer_ids: list[int] = Field(min_length=1)


class AddressBookAddByFilterRequest(BaseModel):
    search: str | None = None
    filter_rules: FilterGroupSchema | None = None


class AddressBookAddFromSegmentRequest(BaseModel):
    segment_id: int
    target_total: int | None = Field(default=None, ge=1)
    order_by: Literal["rating_desc", "added_desc", "random", "id_desc"] = "rating_desc"


class SendPulseConfigRequest(BaseModel):
    client_id: str = Field(min_length=1)
    client_secret: str = Field(min_length=1)


class SendPulseSyncRequest(BaseModel):
    remote_book_id: int
    update_mode: Literal["update_changed", "fill_empty"] = "update_changed"
    default_tags: list[str] = Field(default_factory=list)
    reset_default_tags: bool = False


class SendPulsePushRequest(BaseModel):
    local_book_id: int
    remote_book_id: int | None = None
    remote_book_name: str | None = None


class DomainRuleUpsertRequest(BaseModel):
    pattern: str = Field(min_length=2, max_length=120)
    rule_type: Literal["allow", "block"]
    note: str = Field(default="", max_length=200)


class DomainModeRequest(BaseModel):
    mode: Literal["blacklist", "whitelist"]
