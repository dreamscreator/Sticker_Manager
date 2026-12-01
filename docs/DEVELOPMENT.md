# Guía de Desarrollo

## Estructura del repositorio
- `backend/`: FastAPI + SQLAlchemy + Alembic + pytest.
- `frontend/`: Angular 19 + Tailwind CSS v4 + Angular CDK.
- `android-importer/`: Kotlin + Jetpack Compose + ContentProvider.
- `e2e/`: Pruebas end-to-end con Playwright.
- `scripts/`: Scripts PowerShell para Windows 11.

## Ejecutar pruebas del backend
```powershell
cd backend
.venv\Scripts\python.exe -m pytest -v -s
```

## Compilar frontend
```powershell
cd frontend
npm run build
```

## Migraciones de base de datos
```powershell
cd backend
.venv\Scripts\alembic.exe revision --autogenerate -m "descripcion"
.venv\Scripts\alembic.exe upgrade head
```
