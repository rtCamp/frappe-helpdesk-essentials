# Serves /helpdesk with this app's build (www/helpdesk/index.html) in place of Helpdesk's. Frappe
# resolves the page from the last installed app first, and this app is always installed after
# Helpdesk. The page context is Helpdesk's own.
from helpdesk.www.helpdesk.index import get_context, no_cache
