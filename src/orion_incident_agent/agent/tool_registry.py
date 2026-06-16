TOOLS = [
    {
        "name": "query_datadog",
        "description": (
            "Search Datadog logs for a given deployment. "
            "Datadog is a broad observability platform — use it for PHP exceptions, application errors, "
            "job lifecycle events, queue metrics, MQTT health, alerts, and any custom instrumentation. "
            "Note: Datadog truncates nested objects beyond 9 levels — use CloudWatch for deep context."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Datadog log search syntax. Deployment is already scoped via env: tag — do not add it. E.g. 'WorkflowJobNotFoundException' or 'trip::57679950::61532631'",
                },
                "time_range": {
                    "type": "string",
                    "enum": ["last_1_hour", "last_2_hours", "last_24_hours"],
                    "description": "Time window to search",
                },
                "level": {
                    "type": "string",
                    "enum": ["debug", "info", "warning", "error"],
                    "description": "Exact log level to filter. Defaults to 'error'. To see warnings AND errors, omit this parameter and include level filters in your query.",
                },
            },
            "required": ["query", "time_range"],
        },
    },
    {
        "name": "list_cloudwatch_log_groups",
        "description": (
            "List available AWS CloudWatch log groups. "
            "ALWAYS call this before query_cloudwatch so you know which log groups exist. "
            "Log groups follow the pattern: pltsci-orion-<service>-group-<deployment>, "
            "e.g. 'pltsci-orion-public-api-laravel-requests-group-kage'. "
            "Always use prefix='pltsci-orion' to list all Orion groups, "
            "then pick the ones ending in the deployment name."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "prefix": {
                    "type": "string",
                    "description": "Log group name prefix. Use 'pltsci-orion' to find all Orion log groups.",
                },
            },
            "required": [],
        },
    },
    {
        "name": "query_cloudwatch",
        "description": (
            "Search AWS CloudWatch logs. "
            "Use for queue worker logs, deep nested context, or when Datadog results seem truncated. "
            "Always call list_cloudwatch_log_groups first. "
            "For historical queries use start_time and end_time (ISO 8601, e.g. '2026-03-17T00:00:00') "
            "instead of time_range."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "log_group": {
                    "type": "string",
                    "description": "CloudWatch log group name from list_cloudwatch_log_groups",
                },
                "filter_pattern": {
                    "type": "string",
                    "description": "CloudWatch filter pattern, e.g. '57679950' or 'GeocoderTimeout'",
                },
                "time_range": {
                    "type": "string",
                    "enum": ["last_1_hour", "last_2_hours", "last_24_hours"],
                    "description": "Use for recent queries. Ignored when start_time is provided.",
                },
                "start_time": {
                    "type": "string",
                    "description": "ISO 8601 start time for historical queries, e.g. '2026-03-17T00:00:00'",
                },
                "end_time": {
                    "type": "string",
                    "description": "ISO 8601 end time, e.g. '2026-03-31T23:59:59'. Defaults to now if omitted.",
                },
            },
            "required": ["log_group", "filter_pattern"],
        },
    },
    {
        "name": "query_cloudwatch_insights",
        "description": (
            "Run a CloudWatch Logs Insights query against a log group. "
            "Use this (not query_cloudwatch) when you need to filter on nested JSON fields "
            "like context.request.decoded_path, context.job_id, etc. "
            "Always call list_cloudwatch_log_groups first to confirm the log group name. "
            "For HTTP request logs use 'pltsci-orion-public-api-laravel-requests-group-<deployment>'. "
            "Log entry structure: context.request.{method,decoded_path,body}, "
            "context.response.{status,body.message,body.status_code}. "
            "For 4xx/5xx errors always include context.response.body.message in your fields clause "
            "to get the exact exception message (e.g. 'Cannot modify completed step ...'). "
            "Example query: \"fields @timestamp, context.request.method, context.request.decoded_path, "
            "context.response.status, context.response.body.message "
            "| filter context.request.decoded_path like /trip::57679950::61532631/ "
            "| sort @timestamp asc | limit 200\""
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "log_group": {
                    "type": "string",
                    "description": "CloudWatch log group name from list_cloudwatch_log_groups",
                },
                "query_string": {
                    "type": "string",
                    "description": "CloudWatch Logs Insights query string",
                },
                "time_range": {
                    "type": "string",
                    "enum": ["last_1_hour", "last_2_hours", "last_24_hours"],
                    "description": "Use for recent queries. Ignored when start_time is provided.",
                },
                "start_time": {
                    "type": "string",
                    "description": "ISO 8601 start time, e.g. '2026-03-17T00:00:00'",
                },
                "end_time": {
                    "type": "string",
                    "description": "ISO 8601 end time, e.g. '2026-03-31T23:59:59'",
                },
            },
            "required": ["log_group", "query_string"],
        },
    },
    {
        "name": "query_incident_history",
        "description": (
            "Search the last 30 days of CloudWatch request logs for recurring occurrences of the same exception pattern. "
            "Call this after identifying an exception (e.g. 'CompletedStepCannotBeModified', 'ExistingActiveJob') "
            "to determine if it is a one-off or a recurring pattern. "
            "Returns: total occurrence count, first/last seen timestamps, and top affected API paths. "
            "Always call list_cloudwatch_log_groups first to confirm the log group name."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "exception_pattern": {
                    "type": "string",
                    "description": "Substring to search for in context.response.body.message, e.g. 'Cannot modify completed step' or 'already has an active job'",
                },
                "log_group": {
                    "type": "string",
                    "description": "CloudWatch log group name, e.g. 'pltsci-orion-public-api-laravel-requests-group-cre'",
                },
                "lookback_days": {
                    "type": "integer",
                    "description": "How many days back to search (default 30, max 90)",
                },
            },
            "required": ["exception_pattern", "log_group"],
        },
    },
    {
        "name": "query_kibana",
        "description": (
            "Search Kibana logs and dashboards. "
            "Kibana provides a user-friendly view over the same logs as CloudWatch, plus dashboards and metrics. "
            "Use for 4xx/5xx error rates, request path analysis, live monitoring, and log-based investigation. "
            "Does NOT contain queue or worker logs — use CloudWatch for those."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "KQL query, e.g. 'context.request.decoded_path:jobs AND context.response.status:500'",
                },
                "time_range": {
                    "type": "string",
                    "enum": ["last_1_hour", "last_2_hours", "last_24_hours"],
                },
            },
            "required": ["query", "time_range"],
        },
    },
    {
        "name": "search_codebase",
        "description": (
            "Search the orion-workflow PHP codebase by keyword. "
            "Use when you see an exception class or log message and want to find where it is defined or emitted."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "type": "string",
                    "description": "Class name, exception name, method name, or log message fragment",
                },
            },
            "required": ["keyword"],
        },
    },
    {
        "name": "read_codebase_file",
        "description": (
            "Read a specific PHP file from the orion codebase. "
            "Use after search_codebase to understand why code behaves a certain way."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path from pltsci-orion root, e.g. 'packages/orion-workflow/src/app/Services/StepService.php'",
                },
                "line_hint": {
                    "type": "integer",
                    "description": "Optional line number to focus the context window around (±20 lines)",
                },
            },
            "required": ["path"],
        },
    },
]
