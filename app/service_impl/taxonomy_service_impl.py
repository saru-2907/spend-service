from typing import List, Optional
from datetime import datetime, timezone
from typing import cast
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.taxonomy_service import TaxonomyService
from app.repositories.category_repository import CategoryRepository
from app.repositories.transaction_repository import TransactionRepository
from app.repositories.classification_repository import (
    ClassificationRuleRepository,
    ClassificationDecisionRepository,
)
from app.schemas.category import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
    CategoryTreeNode,
    CategoryImpactPreview,
)


class CategoryNotFoundError(Exception):
    pass


class DuplicateCategoryCodeError(Exception):
    pass


class CategoryCycleError(Exception):
    pass


class TaxonomyServiceImpl(TaxonomyService):
    """
    Concrete implementation of the TaxonomyService interface.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.category_repo = CategoryRepository(session)
        self.transaction_repo = TransactionRepository(session)
        self.rule_repo = ClassificationRuleRepository(session)
        self.decision_repo = ClassificationDecisionRepository(session)

    async def _descendant_ids(self, workspace_id: str, category_id: str) -> set[str]:
        """
        Walk the tree downward to collect every descendant id, used to
        block a reparent that would create a cycle.
        """
        all_categories = await self.category_repo.find_all_by_workspace(workspace_id)
        children_by_parent: dict[str, list[str]] = {}
        for c in all_categories:
            parent_id = c.parent_category_id
            if parent_id is not None:
                children_by_parent.setdefault(str(parent_id), []).append(str(c.id))

        out: set[str] = set()
        stack = list(children_by_parent.get(category_id, []))
        while stack:
            cid = stack.pop()
            if cid in out:
                continue
            out.add(cid)
            stack.extend(children_by_parent.get(cid, []))

        return out

    async def get_tree(self, workspace_id: str) -> List[CategoryTreeNode]:
        categories = await self.category_repo.find_all_by_workspace(workspace_id)

        nodes: dict[str, CategoryTreeNode] = {
            cast(str, c.id): CategoryTreeNode(
                id=cast(str, c.id),
                code=cast(str, c.code),
                name=cast(str, c.name),
                level=cast(int, c.level),
                status=cast(str, c.status),
                addressability_status=cast(str, c.addressability_status),
                display_order=cast(int, c.display_order),
                children=[],
            )
            for c in categories
        }
        roots: List[CategoryTreeNode] = []
        for c in categories:
            node = nodes[cast(str, c.id)]
            parent_id = cast(Optional[str], c.parent_category_id)
            if parent_id is not None and parent_id in nodes:
                nodes[parent_id].children.append(node)
            else:
                roots.append(node)
        return roots

    async def create_category(
        self, workspace_id: str, payload: CategoryCreate, actor_id: Optional[str]
    ) -> CategoryResponse:
        existing = await self.category_repo.find_by_code(workspace_id, payload.code)
        if existing is not None:
            raise DuplicateCategoryCodeError(payload.code)

        level = 0
        if payload.parent_category_id:
            parent = await self.category_repo.find_one_in_workspace(
                workspace_id, payload.parent_category_id
            )
            if parent is None:
                raise CategoryNotFoundError(payload.parent_category_id)
            level = parent.level + 1

        data = payload.model_dump()
        data["level"] = level
        data["status"] = "ACTIVE"
        data["addressability_status"] = (
            "UNREVIEWED"  # never guessed, always starts Unreviewed
        )
        data["created_by"] = actor_id
        data["updated_by"] = actor_id

        category = await self.category_repo.create(data)
        return CategoryResponse.model_validate(category)

    async def update_category(
        self,
        workspace_id: str,
        category_id: str,
        payload: CategoryUpdate,
        actor_id: Optional[str],
    ) -> CategoryResponse:
        category = await self.category_repo.find_one_in_workspace(
            workspace_id, category_id
        )
        if category is None:
            raise CategoryNotFoundError(category_id)

        update_data = payload.model_dump(exclude_unset=True)

        if "parent_category_id" in update_data:
            new_parent_id = update_data["parent_category_id"]
            if new_parent_id == category_id:
                raise CategoryCycleError("A category cannot be its own parent.")
            if new_parent_id:
                descendants = await self._descendant_ids(workspace_id, category_id)
                if new_parent_id in descendants:
                    raise CategoryCycleError(
                        "Cannot move a category under one of its own descendants."
                    )
                new_parent = await self.category_repo.find_one_in_workspace(
                    workspace_id, new_parent_id
                )
                if new_parent is None:
                    raise CategoryNotFoundError(new_parent_id)
                update_data["level"] = new_parent.level + 1
                # NOTE: does not recursively refresh descendant `level` values.
                # Add a recursive pass here if downstream code depends on
                # descendant.level staying accurate after a reparent.
            else:
                update_data["level"] = 0

        update_data["updated_by"] = actor_id
        update_data["updated_at"] = datetime.now(timezone.utc)

        updated = await self.category_repo.update(category_id, update_data)
        return CategoryResponse.model_validate(updated)

    async def deactivate_category(
        self, workspace_id: str, category_id: str, actor_id: Optional[str]
    ) -> CategoryResponse:
        """
        Soft-deactivate only — categories are never hard-deleted once they
        have any transaction/rule/decision history. Deactivation is always
        allowed regardless of existing history: INACTIVE categories cannot
        receive new classifications/rules, but historical classifications
        remain traceable to the same category ID.
        """
        category = await self.category_repo.find_one_in_workspace(
            workspace_id, category_id
        )
        if category is None:
            raise CategoryNotFoundError(category_id)

        updated = await self.category_repo.update(
            category_id,
            {
                "status": "INACTIVE",
                "updated_by": actor_id,
                "updated_at": datetime.now(timezone.utc),
            },
        )
        return CategoryResponse.model_validate(updated)

    async def get_impact_preview(
        self, workspace_id: str, category_id: str
    ) -> CategoryImpactPreview:
        category = await self.category_repo.find_one_in_workspace(
            workspace_id, category_id
        )
        if category is None:
            raise CategoryNotFoundError(category_id)

        transaction_count = await self.transaction_repo.count_by_category(
            workspace_id, category_id
        )
        active_rules = await self.rule_repo.find_active_by_target_category(
            workspace_id, category_id
        )
        decision_count = await self.decision_repo.count_referencing_category(
            workspace_id, category_id
        )

        children = await self.category_repo.find_children(workspace_id, category_id)

        return CategoryImpactPreview(
            category_id=category_id,
            transaction_count=transaction_count,
            decision_count=decision_count,
            active_rule_count=len(active_rules),
            active_rule_names=[cast(str, r.name) for r in active_rules],
            child_count=len(children),
            child_ids=[cast(str, c.id) for c in children],
            future_only=True,
        )
