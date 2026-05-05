from agentops_api.schemas.ingestion import TraceBatchAccepted, TraceBatchIn, TraceBatchOut


class IngestionService:
    def ingest_batch(self, project_id: str, batch: TraceBatchIn) -> TraceBatchOut:
        _ = project_id
        return TraceBatchOut(
            accepted=TraceBatchAccepted(
                traces=len(batch.traces),
                spans=len(batch.spans),
                tool_calls=len(batch.tool_calls),
                mcp_messages=len(batch.mcp_messages),
            ),
            rejected=[],
        )
