from __future__ import annotations

from collections import defaultdict

from src.models import CleanedArticle, RemoteDocState, SyncPlan

def build_sync_plan(
    local_articles: list[CleanedArticle],
    remote_docs: list[RemoteDocState],
) -> SyncPlan:
    remote_by_article: dict[str, list[RemoteDocState]] = defaultdict(list)
    for doc in remote_docs:
        if doc.article_id:
            remote_by_article[doc.article_id].append(doc)

    plan = SyncPlan()

    for article in local_articles:
        existing_docs = remote_by_article.get(article.article_id, [])
        if not existing_docs:
            plan.to_add.append(article)
            continue

        matching_docs = [doc for doc in existing_docs if doc.content_hash == article.content_hash]
        if matching_docs:
            plan.skipped.append(article)
            keep_name = matching_docs[0].document_name
            for doc in existing_docs:
                if doc.document_name != keep_name:
                    plan.duplicates_to_delete.append(doc)
        else:
            plan.to_update.append((article, existing_docs))

    return plan
