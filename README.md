# Specialty Coffee Store

A backend-focused e-commerce platform for specialty coffee, built around coffee-origin transparency, structured product information, reliable order management, and maintainable software architecture.

**Project Status:** Early development. The PostgreSQL database foundation, SQLAlchemy ORM models, application configuration, and initial Alembic migrations are implemented. API development, application services, automated testing, and storefront functionality are planned stages.

---

## Table of Contents

- [Overview](#overview)
- [Project Goals](#project-goals)
- [Domain Model](#domain-model)
- [Database Design](#database-design)
  - [Entity Relationship Diagram](#entity-relationship-diagram)
  - [Order Item Snapshots](#order-item-snapshots)
- [Architecture](#architecture)
- [Technology Stack](#technology-stack)
- [Data Integrity](#data-integrity)
  - [Database Constraints](#database-constraints)
  - [Indexes](#indexes)
  - [Referential Integrity](#referential-integrity)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Environment Configuration](#environment-configuration)
- [Database Migrations](#database-migrations)
- [Testing and Verification](#testing-and-verification)
- [Development Roadmap](#development-roadmap)
- [Development Principles](#development-principles)
- [Repository](#repository)

---

## Overview

Specialty Coffee Store is an evolving e-commerce backend project designed for a specialty coffee retailer.

Unlike a generic product catalog, the product domain is designed to represent the characteristics that distinguish specialty coffee products, including:

- Country and region of origin
- Coffee variety
- Growing altitude
- Processing method
- Tasting notes
- Product weight
- Pricing and inventory availability

The broader application is intended to support the e-commerce lifecycle, including product discovery, customer management, order creation, discount application, and payment tracking.

The project is being developed incrementally, starting with the relational database foundation and gradually expanding toward a complete backend application and storefront.

The primary focus is on data integrity, explicit business rules, clear application boundaries, and practical backend engineering principles.

## Project Goals

The main engineering objectives are:

- Design a normalized and maintainable relational database.
- Model specialty coffee products using structured domain-specific attributes.
- Enforce important business rules at the database level.
- Build a modular backend with clear separation of responsibilities.
- Implement reliable product, customer, and order management.
- Preserve historical order information independently of future catalog changes.
- Establish a version-controlled database migration workflow.
- Develop automated tests for application behavior and data integrity.
- Prepare the application for containerization and deployment.

## Domain Model

The current database schema contains nine tables representing the core business entities.

| Entity | Responsibility |
|---|---|
| Products | Coffee product information, origin, processing, pricing, weight, and inventory |
| Categories | Product classification |
| Product Category | Many-to-many relationship between products and categories |
| Users | Customer and administrator accounts |
| Addresses | Customer shipping addresses |
| Orders | Order details, shipping information, pricing, and status |
| Order Items | Purchased product information, quantities, and price snapshots |
| Coupons | Discount rules, validity periods, and usage limits |
| Payments | Payment amounts, methods, transaction references, and statuses |

The database structure provides the foundation for implementing the application's business workflows.

## Database Design

The database is implemented using PostgreSQL and SQLAlchemy 2.x ORM mappings.

The schema is organized around relational entities and explicit foreign-key relationships. It also includes database-level constraints and indexes to protect important business rules.

### Entity Relationship Diagram

The following is a simplified representation of the current relational database structure.

```mermaid
erDiagram
    USERS ||--o{ ADDRESSES : has
    USERS ||--o{ ORDERS : places
    CATEGORIES ||--o{ PRODUCT_CATEGORY : contains
    PRODUCTS ||--o{ PRODUCT_CATEGORY : belongs_to
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
    COUPONS o|--o{ ORDERS : applied_to
    ORDERS ||--o{ PAYMENTS : has

    USERS {
        int id PK
        string full_name
        string email UK
        string hashed_password
        boolean is_active
        boolean is_admin
    }

    PRODUCTS {
        int id PK
        string name
        string slug
        string origin_country
        string origin_region
        string variety
        int altitude
        string processing
        string tasting_notes
        int weight_grams
        decimal price
        int stock
        boolean is_active
    }

    CATEGORIES {
        int id PK
        string name
        string slug
        string description
    }

    PRODUCT_CATEGORY {
        int product_id PK, FK
        int category_id PK, FK
    }

    ADDRESSES {
        int id PK
        int user_id FK
        string recipient_name
        string phone
        string country
        string city
        string address_line
        string postal_code
        boolean is_default
    }

    ORDERS {
        int id PK
        string order_number UK
        int user_id FK
        int coupon_id FK
        string status
        decimal subtotal
        decimal discount_amount
        decimal shipping_cost
        decimal total
    }

    ORDER_ITEMS {
        int id PK
        int order_id FK
        int product_id FK
        string product_name
        int product_weight_grams
        string product_origin_country
        string product_processing
        int quantity
        decimal unit_price
        decimal total_price
    }

    COUPONS {
        int id PK
        string code
        string discount_type
        decimal discount_value
        int usage_limit
        int used_count
        datetime starts_at
        datetime expires_at
        boolean is_active
    }

    PAYMENTS {
        int id PK
        int order_id FK
        decimal amount
        string payment_method
        string status
        string transaction_id
        datetime created_at
        datetime updated_at
    }
```

The diagram focuses on the main entities, selected attributes, and their relationships. It is not intended to replace the complete SQLAlchemy model definitions or database schema.

### Order Item Snapshots

An important database design decision is the use of product snapshots in order items.

When a customer purchases a product, selected product attributes are stored directly in the corresponding order item.

These attributes include:

- Product name
- Product weight
- Country of origin
- Processing method
- Unit price at the time of purchase

This approach preserves historical order information independently of subsequent catalog changes.

For example, changing a product's name, weight, or processing information in the catalog does not automatically change the corresponding information recorded in an existing order item.

This is particularly important in e-commerce systems, where historical transactions should remain consistent even when product information changes.

## Architecture

The project is intended to follow a **Modular Monolith** architectural approach.

The goal is to maintain a single deployable application while separating responsibilities into clearly defined components.

This approach provides a practical balance between maintainability, development simplicity, and future extensibility without introducing the operational complexity of microservices.

The intended application layers are:

| Layer | Responsibility |
|---|---|
| Routers | HTTP endpoints and request handling |
| Schemas | Request validation and response serialization |
| Services | Business logic and application workflows |
| Models | SQLAlchemy ORM entities and relationships |
| Database | PostgreSQL connectivity, sessions, and persistence |
| Core | Application configuration and shared infrastructure |

The current repository contains the core configuration, database access components, and ORM model foundations.

The router, schema, and service packages have been created, but their application functionality has not yet been implemented.

The architecture will evolve as application features are developed.

## Technology Stack

The following table distinguishes technologies currently used in the project from those planned for later development.

| Technology | Purpose | Status |
|---|---|---|
| Python 3.13 | Primary programming language | In use |
| PostgreSQL | Relational database | In use |
| SQLAlchemy 2.x | ORM and database interaction | In use |
| Alembic | Database schema migrations | In use |
| Pydantic v2 | Data validation and serialization | Fundamentals completed; application schemas planned |
| Pydantic Settings | Environment-based configuration | In use |
| FastAPI | Backend API framework | Planned |
| Pytest | Automated testing framework | Structured test suite planned |
| HTTPX | HTTP and API testing | Planned |
| Jinja2 | Server-side templating | Planned |
| HTMX | Interactive frontend integration | Planned |
| HTML, CSS, JavaScript | Storefront presentation layer | Planned |
| Docker | Application containerization | Planned |
| Linux | Deployment environment | Planned |

The project currently uses modern SQLAlchemy declarative mappings with Python type annotations.

Technology versions and dependencies are managed through `requirements.txt`. Dependency version pinning is a future maintenance task.

## Data Integrity

Data integrity is a central consideration in the database design.

The PostgreSQL schema uses constraints, indexes, and foreign keys to enforce important business rules at the database level rather than relying exclusively on application-level validation.

### Database Constraints

Implemented database constraints include:

- Product prices and weights must be positive.
- Inventory quantities cannot be negative.
- Order item quantities must be greater than zero.
- Order item totals must equal unit price multiplied by quantity.
- Order totals must equal subtotal minus discount plus shipping cost.
- Discount amounts cannot be negative or exceed the order subtotal.
- Coupon percentages cannot exceed 100%.
- Coupon expiration must be later than its start date.
- Payment amounts must be positive.
- Order and payment statuses must belong to their defined sets.

These constraints help prevent invalid records from being stored, including when data is inserted or modified outside the normal application workflows.

### Indexes

The schema includes indexes for relational fields and commonly queried data.

It also uses functional unique indexes for case-insensitive uniqueness, including:

- Product slugs
- Category names and slugs
- User email addresses
- Coupon codes

A partial unique index ensures that a user can have only one default shipping address.

These indexes support data consistency and provide a foundation for efficient database queries.

### Referential Integrity

Foreign keys and deletion rules protect relationships between business entities.

For example, referenced products and orders cannot be deleted while their order items still reference them.

This behavior helps preserve historical order information and prevents accidental loss of important business records.

## Project Structure

The current repository structure is organized as follows:

```text
coffee_store/
│
├── alembic/
│   ├── versions/
│   │   ├── d22d16c74ff2_initial_database_schema.py
│   │   └── 2b7d428de38e_finalize_database_models.py
│   ├── env.py
│   ├── README
│   └── script.py.mako
│
├── app/
│   ├── core/
│   │   ├── __init__.py
│   │   └── config.py
│   │
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── session.py
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── address.py
│   │   ├── category.py
│   │   ├── coupon.py
│   │   ├── order.py
│   │   ├── order_item.py
│   │   ├── payment.py
│   │   ├── product.py
│   │   ├── product_category.py
│   │   └── user.py
│   │
│   ├── routers/
│   │   └── __init__.py
│   │
│   ├── schemas/
│   │   └── __init__.py
│   │
│   ├── services/
│   │   └── __init__.py
│   │
│   └── __init__.py
│
├── tests/
│   └── __init__.py
│
├── .env.example
├── .gitignore
├── alembic.ini
├── requirements.txt
├── README.md
└── test_*.py
```

The root-level `test_*.py` files currently contain initial database and ORM verification scripts. They are separate from a fully structured automated test suite, which will be developed as application functionality is introduced.

The `tests/` package is currently a placeholder for the future organized test suite.

## Getting Started

The following steps prepare the current database foundation for local development.

### Prerequisites

Before setting up the project, make sure the following are available:

- Python 3.13
- PostgreSQL
- Git
- A terminal and code editor

### 1. Clone the Repository

```bash
git clone https://github.com/nazaninramin69-sys/coffee-store.git
cd coffee-store
```

### 2. Create a Virtual Environment

On Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

On Linux or macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

With the virtual environment activated:

```bash
pip install -r requirements.txt
```

### 4. Create the PostgreSQL Database

Create a PostgreSQL database named:

```text
coffee_store
```

Make sure the PostgreSQL server is running and that the database user has the necessary permissions.

### 5. Configure Environment Variables

Create a local `.env` file from the provided example:

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

On Linux or macOS:

```bash
cp .env.example .env
```

Update the database connection string with your local PostgreSQL credentials.

See [Environment Configuration](#environment-configuration) for details.

### 6. Apply Database Migrations

After configuring the database connection:

```bash
alembic upgrade head
```

This applies the available Alembic migrations and brings the database schema to the latest revision.

**Current limitation:** The repository is still in its database-foundation stage. A complete FastAPI application entry point and storefront are planned and are not yet available as runnable application features.

## Environment Configuration

The project uses environment-based configuration through Pydantic Settings.

The `.env.example` file provides the initial configuration template:

```dotenv
APP_NAME=Specialty Coffee Store
DEBUG=true
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/coffee_store
```

| Variable | Description |
|---|---|
| `APP_NAME` | Application name |
| `DEBUG` | Development/debug configuration |
| `DATABASE_URL` | PostgreSQL connection URL using the Psycopg driver |

Replace `YOUR_PASSWORD` with the password of your local PostgreSQL user.

The actual `.env` file contains local configuration and must not be committed to Git.

The repository includes `.gitignore` rules to exclude environment files while keeping `.env.example` available as a safe configuration template.

Never store real database passwords, API keys, or other credentials in the public repository.

## Database Migrations

Alembic is used to manage database schema changes.

The current migration history contains two revisions:

| Revision | Description |
|---|---|
| `d22d16c74ff2` | Initial database schema |
| `2b7d428de38e` | Finalization of database models |

The migration workflow provides version control for database structure and allows schema changes to be applied incrementally.

To apply all available migrations:

```bash
alembic upgrade head
```

To inspect the current database revision:

```bash
alembic current
```

To view migration history:

```bash
alembic history
```

Database model changes should be reviewed before generating or applying new migrations.

Migration scripts must be checked for their effects on existing data and database constraints before execution.

## Testing and Verification

The project currently includes initial verification scripts for database models, relationships, constraints, and CRUD operations.

These scripts were used during the development of the initial database foundation.

They are not yet a complete, isolated, or fully automated Pytest suite.

The current verification work covers areas such as:

- SQLAlchemy model configuration and relationships
- Product and category relationships
- Product CRUD operations
- Product uniqueness constraints
- Order and order item relationships
- Order item snapshot behavior
- User and address relationships
- Coupon and order relationships
- Payment-related model behavior

A structured testing approach using Pytest and HTTPX is planned for later development stages.

The future test suite will focus on isolated tests, predictable test data, business-rule verification, and API behavior.

## Development Roadmap

Development is organized into incremental stages.

| Stage | Focus | Status |
|---|---|---|
| 1 | Project structure and environment configuration | Completed |
| 2 | PostgreSQL database design and SQLAlchemy ORM models | Completed |
| 3 | Initial Alembic migrations and schema verification | Completed |
| 4 | HTTP, API, JSON, and Pydantic fundamentals | Completed |
| 5 | Git and GitHub repository workflow | Completed |
| 6 | FastAPI application foundation and API implementation | Planned |
| 7 | Application schemas and service layer | Planned |
| 8 | Authentication, authorization, and business workflows | Planned |
| 9 | Structured automated testing | Planned |
| 10 | Storefront development using Jinja2 and HTMX | Planned |
| 11 | Docker, Linux, and deployment | Planned |
| 12 | AI integration and data-oriented capabilities | Future direction |

The roadmap may evolve as the project progresses and new technical requirements emerge.

## Development Principles

The project follows several engineering principles:

**1. Database Integrity First**

Critical business rules should be enforced at the database level whenever appropriate, rather than relying exclusively on application validation.

**2. Clear Separation of Responsibilities**

Application components should have well-defined responsibilities and avoid unnecessary coupling.

**3. Incremental Development**

Features should be implemented in manageable stages, with existing functionality reviewed before introducing additional complexity.

**4. Maintainable Database Evolution**

Schema changes should be version-controlled through Alembic migrations and reviewed before execution.

**5. Explicit Business Rules**

Important calculations, relationships, and data constraints should be represented clearly and consistently.

**6. Testable Design**

Application components should be developed with verification and automated testing in mind.

**7. Practical Engineering Decisions**

Technology and architectural choices should serve the actual requirements of the project rather than introduce complexity without a clear benefit.

## Repository

**GitHub Repository:** [nazaninramin69-sys/coffee-store](https://github.com/nazaninramin69-sys/coffee-store)

This repository documents the ongoing development of a specialty coffee e-commerce platform, beginning with its relational database foundation and progressing toward a maintainable backend application.