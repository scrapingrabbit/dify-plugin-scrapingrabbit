from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

import sr_runtime


class ScrapingRabbitProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        try:
            # The credit balance endpoint is free, so checking a key costs nothing.
            sr_runtime.call(credentials.get("api_key", ""), "account_credits", {})
        except Exception as e:
            raise ToolProviderCredentialValidationError(str(e))
