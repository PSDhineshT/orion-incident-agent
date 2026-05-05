TOOLS = [
    {
        "name": "query_datadog",
        "description": (
            "Search Datadog logs for a given deployment. "
            "Use for PHP exceptions, job lifecycle events, application errors. "
            "Note: Datadog truncates nested objects beyond 9 levels — use CloudWatch for deep context."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Datadog log search syntax, e.g. 'job_id:JOB-8821'",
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
            "Common log groups: /orion/worker-queues, /orion/php-app."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "log_group": {
                    "type": "string",
                    "description": "CloudWatch log group name, e.g. '/orion/worker-queues'",
                },
                "filter_pattern": {
                    "type": "string",
                    "description": "CloudWatch filter pattern, e.g. 'JOB-8821 GeocoderTimeout'",
                },
                "time_range": {
                    "type": "string",
                    "enum": ["last_1_hour", "last_2_hours", "last_24_hours"],
                },
            },
            "required": ["log_group", "filter_pattern", "time_range"],
        },
    },
    {
        "name": "query_kibana",
        "description": (
            "Search Kibana for API request logs (HTTP layer only). "
            "Use to find 4xx/5xx errors and request paths. "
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
