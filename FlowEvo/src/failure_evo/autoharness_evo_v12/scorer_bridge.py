"""No scoring capability in preparation."""
def score(*args,**kwargs): raise PermissionError('PREPARATION_ONLY_OFFICIAL_SCORING_DISABLED')
