from sjayp_vet.api.portal import session_boot

no_cache = 1


def get_context(context):
	context.no_cache = 1
	context.boot = session_boot()
