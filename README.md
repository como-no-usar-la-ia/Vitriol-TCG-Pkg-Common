# mtcg-common

Shared utilities for MTCG microservices.

## Installation

```bash
cd packages/mtcg-common
pip install -e .
```

## Usage

### Configuration

```python
from mtcg_common import BaseServiceSettings

class MyServiceSettings(BaseServiceSettings):
    model_config = SettingsConfigDict(env_prefix="MYSERVICE_")

    # Service-specific settings
    my_custom_field: str = "default"

settings = MyServiceSettings()
```

### Database

```python
from mtcg_common import BaseDatabaseManager

manager = BaseDatabaseManager(settings.database_url)

async with manager.get_session() as session:
    # Use session
    result = await session.execute(query)
```
