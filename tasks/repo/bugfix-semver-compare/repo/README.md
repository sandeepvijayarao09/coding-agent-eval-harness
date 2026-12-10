# semver-lite

Tiny Semantic Versioning 2.0.0 helper used by the release scripts.

```python
from semver import compare, sort_versions, max_version
compare("1.2.3", "1.2.4")      # -1
sort_versions(["1.0.0", "0.9.0"])  # ['0.9.0', '1.0.0']
```
