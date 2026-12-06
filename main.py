from dify_plugin import DifyPluginEnv, Plugin

# Slow endpoints can take up to 70 seconds on the API side.
plugin = Plugin(DifyPluginEnv(MAX_REQUEST_TIMEOUT=120))

if __name__ == "__main__":
    plugin.run()
