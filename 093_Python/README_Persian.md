<div dir="rtl">

# هندبوک جامع و مرحله‌به‌مرحله برنامه‌نویسی پایتون (Python)

[نسخه انگلیسی](README_English.md) · [انتخاب زبان](README.md) · [راهنمای نصب و اجرا](RUNNING_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md) · [مبحث بعدی: هندبوک جامع FastAPI](../094_FastAPI/README_Persian.md)

این هندبوک مستقل و ۱۸ فصلی، **زبان پایتون مدرن را از مفاهیم کاملاً پایه تا سطح مهندسی نرم‌افزار ارشد و محیط Production** به صورت گام‌به‌گام آموزش می‌دهد. هر فصل در پوشه شماره‌گذاری‌شده مجزای خود (`001_` تا `018_`) قرار دارد و شامل دو نسخه کامل فارسی و انگلیسی به همراه پوشه اختصاصی `examples/` حاوی چندین مثال اجرایی شماره‌گذاری‌شده (`001_...py`، `002_...py`، `003_...py`) بدون نیاز به کتابخانه بیرونی است.

---

## پیش‌نیازها و مسیر مطالعه پیشنهادی

- **پیش‌نیازها:** هیچ تجربه قبلی در پایتون لازم نیست؛ آشنایی پایه با ترمینال (Command Prompt / PowerShell در ویندوز یا Bash/Zsh در لینوکس و مک) و یک ویرایشگر کد مانند VS Code کافی است.
- **نیازمندی اجرا:** تمام مثال‌های اجرایی این پوشه **فقط از کتابخانه استاندارد پایتون (Standard Library)** استفاده می‌کنند، بدون نصب پکیج بیرونی اجرا می‌شوند و با **Python 3.10+** سازگار هستند (و روی Python 3.12 تایید شده‌اند). آخرین نسخه‌های رسمی پایدار پایتون همیشه در [python.org/downloads](https://www.python.org/downloads/) منتشر می‌شوند.
- **مسیر مطالعه پیشنهادی:**
  1. **مبانی (فصل‌های 001 تا 006):** نصب، مدل اجرای CPython و بایت‌کد، انواع داده، تغییرپذیری، جریان کنترل، `match/case`، ساختارهای داده اصلی، یونیکد و Regex، توابع و Closureها.
  2. **اصول مهندسی پایتون (فصل‌های 007 تا 011):** ماژول‌ها، پکیج‌ها، محیط‌های مجازی (`venv`/`uv`)، `pathlib`، فایل‌ها و JSON/CSV، مدیریت خطا، Context Managerها، شیءگرایی، Dataclassها، Protocolها و متدهای Dunder.
  3. **پایتون پیشرفته و Production (فصل‌های 012 تا 017):** ژنراتورها، `itertools`، دکوراتورها، Type Hinting، همزمانی (`threading`/`multiprocessing`/`asyncio`)، تست‌نویسی، لاگینگ ساخت‌یافته، پروفایلینگ، SQLite، ساختار داخلی حافظه و بهینه‌سازی الگوریتمی.
  4. **پروژه جامع و تسلط کامل (فصل 018):** پروژه ردیاب هزینه‌ها با معماری تمیز، ۱۲ تمرین سطح‌بندی‌شده با پاسخ کامل و راهنمای عیب‌یابی.

---

## مسیر یادگیری منظم (۱۸ فصل)

| # | فصل | مباحث کلیدی | مثال‌های اجرایی (`examples/`) |
| :---: | :--- | :--- | :--- |
| 001 | [مقدمه و نصب](001_Introduction_and_Installation/001_Introduction_and_Installation_Persian.md) | چرخه اجرای CPython، AST/بایت‌کد، نصب در سیستم‌عامل‌ها (`python.org`، `py`، `uv`، `venv`)، PEP 8 | `001_hello_and_environment_info.py`, `002_bytecode_and_execution_model.py` |
| 002 | [متغیرها، انواع داده و عملگرها](002_Variables_Data_Types_and_Operators/002_Variables_Data_Types_and_Operators_Persian.md) | تایپینگ پویا و قوی، `int`/`float`/`Decimal`، تفاوت `is` و `==`، کپی سطحی و عمیق، عملگر `:=` | `001_numeric_types_and_precision.py`, `002_identity_mutability_and_references.py`, `003_operators_and_walrus.py` |
| 003 | [جریان کنترل و حلقه‌ها](003_Control_Flow_and_Loops/003_Control_Flow_and_Loops_Persian.md) | شرط‌ها، Truthiness، `enumerate`، `zip(strict=True)`، `for...else`، تطبیق الگو (`match/case`) | `001_conditionals_and_truthiness.py`, `002_loops_enumerate_zip_and_else.py`, `003_structural_pattern_matching.py` |
| 004 | [ساختارهای داده پایه](004_Core_Data_Structures/004_Core_Data_Structures_Persian.md) | `list`، `tuple`، `dict`، `set`، `frozenset`، هش‌کردن، Comprehensionها، ماژول `collections` | `001_lists_tuples_and_slicing.py`, `002_dicts_sets_and_hashing.py`, `003_comprehensions_and_collections.py` |
| 005 | [رشته‌ها، یونیکد و Regex](005_Strings_Unicode_and_Regex/005_Strings_Unicode_and_Regex_Persian.md) | تفاوت UTF-8 و Code Point، f-stringها، گروه‌های نام‌دار در `re`، کارایی `join` در برابر `+=` | `001_string_formatting_and_unicode.py`, `002_regex_parsing_and_validation.py`, `003_text_cleaning_and_performance.py` |
| 006 | [توابع، Scope و Closureها](006_Functions_Scope_and_Closures/006_Functions_Scope_and_Closures_Persian.md) | پارامترهای `/` و `*`، `*args`/`**kwargs`، تله آرگومان پیش‌فرض تغییرپذیر، LEGB، `functools` | `001_parameter_kinds_and_mutable_default_trap.py`, `002_legb_scope_and_closures.py`, `003_higher_order_and_functools.py` |
| 007 | [ماژول‌ها، پکیج‌ها و محیط‌های مجازی](007_Modules_Packages_and_Environments/007_Modules_Packages_and_Environments_Persian.md) | سیستم Import، `sys.path`، `__name__ == "__main__"`، پکیج‌ها، `pyproject.toml`، `uv` | `001_module_import_and_name_main.py`, `002_package_layout_and_sys_path.py` |
| 008 | [فایل‌ها، سریال‌سازی و مسیرها](008_Files_Serialization_and_Paths/008_Files_Serialization_and_Paths_Persian.md) | `pathlib.Path`، خواندن جریانی UTF-8، `csv`، کدک سفارشی `json`، نوشتن اتمیک، خطرات `pickle` | `001_pathlib_and_file_streaming.py`, `002_csv_and_json_pipelines.py`, `003_atomic_writes_and_tempfiles.py` |
| 009 | [مدیریت خطا و Context Managerها](009_Error_Handling_and_Context_Managers/009_Error_Handling_and_Context_Managers_Persian.md) | سلسله‌مراتب خطاها، زنجیره‌سازی (`from`)، EAFP در برابر LBYL، `with`، `@contextmanager`، `ExitStack` | `001_custom_exceptions_and_chaining.py`, `002_context_managers_class_and_decorator.py`, `003_exit_stack_and_cleanup.py` |
| 010 | [برنامه‌نویسی شیءگرا (OOP)](010_Object_Oriented_Programming/010_Object_Oriented_Programming_Persian.md) | کلاس‌ها، `@property`، `__slots__`، C3 MRO، ترکیب در برابر ارث‌بری، `@dataclass`، `ABC`، `Protocol` | `001_classes_properties_and_slots.py`, `002_inheritance_mro_and_composition.py`, `003_dataclasses_abc_and_protocols.py` |
| 011 | [مدل داده پایتون و متدهای Dunder](011_Python_Data_Model_and_Dunder_Methods/011_Python_Data_Model_and_Dunder_Methods_Persian.md) | `__repr__`/`__str__`، `__eq__`/`__hash__`، عملگرهای ریاضی، کالکشن سفارشی، Descriptorها | `001_value_object_and_operators.py`, `002_custom_sequence_container.py`, `003_descriptors_for_validation.py` |
| 012 | [تکرارگرها، ژنراتورها و دکوراتورها](012_Iterators_Generators_and_Decorators/012_Iterators_Generators_and_Decorators_Persian.md) | پروتکل Iterator، `yield`/`yield from`، خط لوله با حافظه O(1)، `itertools`، `@wraps`، Retry | `001_custom_iterator_and_generators.py`, `002_streaming_pipeline_and_itertools.py`, `003_decorators_retry_and_timing.py` |
| 013 | [Type Hintها و تایپینگ استاتیک](013_Type_Hints_and_Static_Typing/013_Type_Hints_and_Static_Typing_Persian.md) | جنریک‌های مدرن، Unionها، `TypedDict`، `Generic[T]`، `Protocol`، `Annotated`، `mypy`/`pyright` | `001_basic_types_unions_and_typeddict.py`, `002_generics_protocols_and_callable.py`, `003_annotated_and_runtime_introspection.py` |
| 014 | [همزمانی، موازی‌سازی و Asyncio](014_Concurrency_Parallelism_and_Asyncio/014_Concurrency_Parallelism_and_Asyncio_Persian.md) | GIL، تفاوت I/O-bound و CPU-bound، `threading` و `Lock`، `asyncio` و `Semaphore`، `ProcessPoolExecutor` | `001_threading_locks_and_pool.py`, `002_asyncio_gather_semaphore_and_timeouts.py`, `003_multiprocessing_cpu_bound.py` |
| 015 | [تست‌نویسی، لاگینگ و اشکال‌زدایی](015_Testing_Logging_and_Debugging/015_Testing_Logging_and_Debugging_Persian.md) | `unittest`، `pytest`، Mocking، لاگینگ JSON، `pdb`، `cProfile`، `tracemalloc` | `001_unittest_and_mocking.py`, `002_structured_logging_setup.py`, `003_profiling_time_and_memory.py` |
| 016 | [کتابخانه استاندارد و دیتابیس SQLite](016_Standard_Library_and_Database_SQLite/016_Standard_Library_and_Database_SQLite_Persian.md) | `datetime` با منطقه زمانی UTC، `secrets`/`scrypt`، کوئری پارامتریک و تراکنش `sqlite3`، `argparse` | `001_datetime_timezones_and_secrets.py`, `002_sqlite3_crud_and_transactions.py`, `003_argparse_cli_tool.py` |
| 017 | [ساختار داخلی پایتون، حافظه و کارایی](017_Python_Internals_Memory_and_Performance/017_Python_Internals_Memory_and_Performance_Persian.md) | شمارش ارجاع، GC چرخه‌ای، `weakref`، `__slots__`، پیچیدگی Big-O، `bisect`، `heapq`، کشینگ | `001_refcount_gc_and_weakref.py`, `002_slots_memory_and_complexity.py`, `003_bisect_heapq_and_caching.py` |
| 018 | [پروژه جامع، تمرین‌ها و پاسخ‌ها](018_Capstone_Project_Exercises_and_Solutions/018_Capstone_Project_Exercises_and_Solutions_Persian.md) | ردیاب هزینه با معماری تمیز، ۱۲ تمرین سطح‌بندی‌شده، پاسخ‌های کامل و راهنمای عیب‌یابی | `001_capstone_expense_tracker.py`, `002_exercise_solutions_verified.py` |

---

## دستورات سریع اجرا و اعتبارسنجی

تمام دستورات زیر را از داخل پوشه `093_Python/` اجرا کنید:

### ویندوز (`cmd /c`)

```bat
cmd /c py -3.12 001_Introduction_and_Installation\examples\001_hello_and_environment_info.py
cmd /c py -3.12 -m unittest discover -s tests -v
```

### لینوکس و مک (Linux / macOS)

```bash
python3 001_Introduction_and_Installation/examples/001_hello_and_environment_info.py
python3 -m unittest discover -s tests -v
```

برای راهنمای کامل نصب در سیستم‌عامل‌های مختلف به [RUNNING_Persian.md](RUNNING_Persian.md) و برای نتایج دقیق اجرای تست‌ها روی این دستگاه به [VALIDATION_Persian.md](VALIDATION_Persian.md) مراجعه کنید. پس از اتمام مسیر پایتون، مستقیماً وارد [هندبوک جامع FastAPI](../094_FastAPI/README_Persian.md) شوید.

</div>
