# ⚠️ Archivo educativo — no usar en producción

Este repositorio se publica **tal como quedó**, como parte de la colección
[«Cómo NO usar la IA»](https://github.com/como-no-usar-la-ia): un museo de
anti-patrones sobre lo que ocurre cuando un sistema grande queda en manos de
agentes de IA sin los controles adecuados.

- **No lo uses en producción.** Credenciales, hosts y datos personales fueron
  reemplazados por placeholders, así que lo más probable es que no funcione.
- **Sin soporte ni mantenimiento.** Las ramas y el historial se conservan a propósito.
- Licencia: [AGPL-3.0](LICENSE). Las marcas y los materiales de terceros
  pertenecen a sus dueños.

---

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
