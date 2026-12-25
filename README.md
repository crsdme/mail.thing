# CustomerFilter

Лёгкий и быстрый инструмент для импорта баз клиентов (CSV, 100 000+ строк), дедупликации по email, динамической сегментации и формирования адресных книг для email-рассылок.

## Архитектура

Проект разделён на независимый **Backend** (слоистая архитектура) и **Frontend** (SPA):

```
backend/
  app/
    core/            # Конфигурация, SQLite WAL + PRAGMA, Composition Root (DI)
    domain/          # Доменные модели и исключения
    infrastructure/
      parsers/       # Strategy Pattern (BaseFileParser, CsvFileParser, ParserRegistry)
                     # Легко расширяется под .xlsx и .sql без правки бизнес-логики
      repositories/  # Изолированные SQL-репозитории (File, Customer, Segment, AddressBook)
      storage.py     # Файловое хранилище загрузок
    services/        # Бизнес-логика (ImportService, FilterBuilder, Customer/Segment/AddressBook/Stats)
    api/v1/          # Тонкие FastAPI-роутеры + Pydantic-схемы
  tests/             # Автотесты и бенчмарк импорта 100 000 строк

frontend/
  src/
    api/             # Типизированный HTTP-клиент
    types/           # Общие TypeScript-интерфейсы
    components/      # Layout, FilterBuilderPanel, Modal
    pages/           # Dashboard, Files & Import, Customers, Segments, AddressBooks
```

## Быстрый запуск (одной командой)

```powershell
.\start.ps1
```

- Frontend: `http://localhost:5173`
- Backend API & Swagger: `http://127.0.0.1:8000/docs`

## Ручной запуск

**Backend:**
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

**Frontend:**
```powershell
cd frontend
npm run dev
```

## Тесты и бенчмарк (100 000 строк)

```powershell
cd backend
.\.venv\Scripts\pytest.exe -s -v
```
