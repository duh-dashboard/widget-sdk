# Dashboard Widget SDK

The `widget-sdk` CMake interface library provides the headers needed to build a widget plugin for the Dashboard application. It exposes the `IWidget` interface, `WidgetContext`, and `WidgetMetadata` — everything the host requires of a plugin and everything a plugin can ask of the host.

## Requirements

- Qt 6.2+ (Widgets)
- CMake 3.21+
- C++20 compiler

## Build and install

```sh
cmake -S . -B build -DCMAKE_INSTALL_PREFIX=~/.local
cmake --build build
cmake --install build
```

After installation, any project that sets `-DCMAKE_PREFIX_PATH=~/.local` can find the SDK with:

```cmake
find_package(widget-sdk REQUIRED)
target_link_libraries(my-widget PRIVATE widget-sdk)
```

## Scaffolding

`create-widget.py` generates a complete widget skeleton from a single name argument.

```sh
python3 create-widget.py <name> [output-dir]
```

`output-dir` defaults to the current directory. The name can be in any common format — the script normalises it:

| Input | Directory | Class | CMake target |
|---|---|---|---|
| `my-feature` | `my-feature/` | `MyFeatureWidget` | `my-feature-widget` |
| `StockTicker` | `stock-ticker/` | `StockTickerWidget` | `stock-ticker-widget` |
| `my_rss_feed` | `my-rss-feed/` | `MyRssFeedWidget` | `my-rss-feed-widget` |

Example — creating a new standalone widget project:

```sh
python3 widget-sdk/create-widget.py my-feature /path/to/my-feature/
```

Or directly into the convenience bundle:

```sh
python3 widget-sdk/create-widget.py my-feature widgets/
```

This produces:

```
my-feature/
    MyFeatureWidget.h
    MyFeatureWidget.cpp
    my-feature.json
    CMakeLists.txt        ← complete standalone CMake project
```

The generated `CMakeLists.txt` is a fully self-contained project — it can be built independently, live in its own git repository, or placed anywhere on disk. To also include it in the convenience bundle, add one line to `widgets/CMakeLists.txt`:

```cmake
add_subdirectory(my-feature)
```

---

# Widget Developer Guide

This guide covers everything you need to build a widget for the Dashboard application — from the plugin contract to data persistence and CMake wiring.

---

## Table of Contents

1. [How the Plugin System Works](#how-the-plugin-system-works)
2. [The IWidget Interface](#the-iwidget-interface)
3. [WidgetMetadata](#widgetmetadata)
4. [WidgetContext](#widgetcontext)
5. [Data Persistence](#data-persistence)
6. [Step-by-step: Creating a Widget](#step-by-step-creating-a-widget)
7. [CMakeLists.txt Template](#cmakeliststxt-template)
8. [Complete Example — Notes Widget](#complete-example--notes-widget)
9. [Built-in Widget Reference](#built-in-widget-reference)
10. [Important Constraints and Gotchas](#important-constraints-and-gotchas)

> **Quick start:** use `create-widget.py` to scaffold all of the above automatically — see [Scaffolding](#scaffolding) above.

---

## How the Plugin System Works

Each widget is a **Qt plugin** — a shared library (`.so`) that the host discovers and loads at runtime using `QPluginLoader`. The host scans the `plugins/` directory next to the application executable for any `.so` files that export the `IWidget` interface.

```
build/
└── dashboard/
    ├── dashboard          ← host executable
    └── plugins/
        ├── libclock-widget.so
        ├── libcalendar-widget.so
        ├── libtodo-widget.so
        ├── libhtop-widget.so
        ├── liblogtail-widget.so
        └── libmy-widget.so   ← your widget ends up here
```

The host never links against your widget at compile time. All interaction happens through the `IWidget` abstract interface.

---

## The IWidget Interface

Every widget must implement this interface, declared in `widget-sdk/include/dashboard/IWidget.h`:

```cpp
namespace dashboard {

class IWidget {
public:
    virtual ~IWidget() = default;

    virtual void initialize(WidgetContext* context) = 0;
    virtual QWidget* createWidget(QWidget* parent = nullptr) = 0;
    virtual QJsonObject serialize() const = 0;
    virtual void deserialize(const QJsonObject& data) = 0;
    virtual WidgetMetadata metadata() const = 0;
};

}
```

### Method responsibilities

#### `initialize(WidgetContext* context)`

Called once immediately after the plugin is loaded, before `createWidget()`. Use this to store the context pointer if you need access to host settings or the theme palette later.

```cpp
void MyWidget::initialize(WidgetContext* context) {
    context_ = context;   // store for later use
}
```

It is safe to leave this empty if you don't need the context.

#### `QWidget* createWidget(QWidget* parent)`

Called by the host to obtain the widget's visual representation. The returned `QWidget` is placed inside a draggable card on the dashboard canvas.

**Key rules:**
- The host passes itself as the `parent` — do not reparent the widget yourself.
- This method may be called again if the widget is re-added after being removed. Design accordingly.
- Any state you want to use during construction (e.g. a saved city name) will already be set by the time this is called on restore, because `deserialize()` is called first. See [Data Persistence](#data-persistence).

```cpp
QWidget* MyWidget::createWidget(QWidget* parent) {
    auto* label = new QLabel("Hello!", parent);
    label->setAlignment(Qt::AlignCenter);
    return label;
}
```

For widgets with more complex UI, define a private `QWidget` subclass in your `.cpp` file and return an instance of it:

```cpp
// MyWidget.cpp

class MyDisplay : public QWidget {
    Q_OBJECT
public:
    explicit MyDisplay(QWidget* parent) : QWidget(parent) { /* setup */ }
};

#include "MyWidget.moc"   // required when Q_OBJECT class is defined in a .cpp

QWidget* MyWidget::createWidget(QWidget* parent) {
    return new MyDisplay(parent);
}
```

#### `QJsonObject serialize() const`

Called by the host whenever the layout is saved (on window close, resize, or widget removal). Return a `QJsonObject` containing all state that should survive an application restart.

Return an **empty object** `{}` if your widget has no persistent state. The host will not write a data file for empty results.

```cpp
QJsonObject MyWidget::serialize() const {
    return {
        {"text",  text_},
        {"count", count_},
    };
}
```

#### `void deserialize(const QJsonObject& data)`

Called by the host during layout restore, **before** `createWidget()`. Restore your widget's state from the JSON object that was previously returned by `serialize()`.

```cpp
void MyWidget::deserialize(const QJsonObject& data) {
    text_  = data["text"].toString("Default");
    count_ = data["count"].toInt(0);
}
```

Because `deserialize()` runs before `createWidget()`, any member variables you restore here are available when the widget's UI is constructed. This is the correct place to restore state — do **not** try to call UI methods here, as no `QWidget` has been created yet.

#### `WidgetMetadata metadata() const`

Returns static descriptive information about your widget. Called by the host at load time to populate the "Add Widget" dialog and to determine sizing constraints.

---

## WidgetMetadata

```cpp
namespace dashboard {

struct WidgetMetadata {
    QString name;           // Display name shown in the Add Widget dialog
    QString version;        // Semver string, e.g. "1.0.0"
    QString author;         // Your name or organisation
    QString description;    // One-line description shown in the Add Widget dialog
    QSize minSize{100, 100};     // Minimum resize boundary
    QSize maxSize{800, 600};     // Maximum resize boundary
    QSize defaultSize{200, 200}; // Initial size when first added to the dashboard
};

}
```

Example:

```cpp
dashboard::WidgetMetadata MyWidget::metadata() const {
    return {
        .name        = "My Widget",
        .version     = "1.0.0",
        .author      = "Jane Developer",
        .description = "Does something useful",
        .minSize     = QSize(150, 100),
        .maxSize     = QSize(600, 400),
        .defaultSize = QSize(280, 180),
    };
}
```

---

## WidgetContext

The `WidgetContext*` passed to `initialize()` is the host's API surface. It provides:

```cpp
namespace dashboard {

class WidgetContext {
public:
    // Read/write per-widget key-value settings (backed by QSettings)
    virtual QVariant setting(const QString& key, const QVariant& defaultValue = {}) const = 0;
    virtual void setSetting(const QString& key, const QVariant& value) = 0;

    // Current application theme
    virtual QPalette palette() const = 0;
    virtual QString themeName() const = 0;
};

}
```

`setting()` / `setSetting()` are useful for lightweight, individual preference values (e.g. a user-chosen unit or display mode). For structured data that needs to survive restarts, use `serialize()` / `deserialize()` instead — those are managed entirely by you.

---

## Data Persistence

### How it works

The host automatically handles saving and loading widget data. Your widget does not deal with file paths or directories.

| Event | What happens |
|---|---|
| App close or window resize | Host calls `serialize()` on every active widget; non-empty results are written to `<AppConfigLocation>/widget-data/<instanceId>.json` |
| App launch (layout restore) | Host calls `deserialize(data)` **then** `createWidget()` for each previously saved widget |
| Widget removed by user | Host deletes the widget's data file |

### Implementing persistence

1. **Declare member variables** for everything you want to persist:

```cpp
// MyWidget.h
private:
    QString city_ = "London";
    QList<QString> items_;
```

2. **Restore in `deserialize()`** — this runs before `createWidget()`:

```cpp
void MyWidget::deserialize(const QJsonObject& data) {
    city_ = data["city"].toString("London");

    items_.clear();
    for (const auto& v : data["items"].toArray())
        items_.append(v.toString());
}
```

3. **Save in `serialize()`**:

```cpp
QJsonObject MyWidget::serialize() const {
    QJsonArray arr;
    for (const auto& item : items_)
        arr.append(item);

    return {{"city", city_}, {"items", arr}};
}
```

4. **Keep member variables in sync** with live UI. If the user can change state inside the widget (e.g. typing in a city, checking a todo item), update the member variable immediately so `serialize()` always reflects current state:

```cpp
// Inside createWidget()
connect(cityInput, &QLineEdit::returnPressed, this, [this, cityInput]() {
    city_ = cityInput->text().trimmed();   // keep member in sync
    fetchWeather();
});
```

### Data file location

Files are stored at:

```
~/.config/Dashboard/widget-data/<instanceId>.json
```

The `<instanceId>` is assigned by the host (e.g. `Clock_1`, `Todo_1`) and remains stable for the lifetime of that widget instance.

---

## Step-by-step: Creating a Widget

### 1. Create a directory for your widget

The widget directory does not have to live inside `widgets/` — it can be anywhere on disk or in its own git repository.

```
my-widget/
    CMakeLists.txt
    MyWidget.h
    MyWidget.cpp
    my-widget.json
```

### 2. Write the plugin metadata JSON

The filename must match what you pass to `Q_PLUGIN_METADATA`. The `Keys` array identifies the plugin to Qt's loader:

```json
{
    "Keys": ["my-widget"]
}
```

The key is a free-form string — by convention, use the same name as your CMake target.

### 3. Declare the class

```cpp
// MyWidget.h
#pragma once

#include <dashboard/IWidget.h>
#include <QObject>

class MyWidget : public QObject, public dashboard::IWidget {
    Q_OBJECT
    Q_INTERFACES(dashboard::IWidget)
    Q_PLUGIN_METADATA(IID IWidget_iid FILE "my-widget.json")

public:
    explicit MyWidget(QObject* parent = nullptr);

    void initialize(dashboard::WidgetContext* context) override;
    QWidget* createWidget(QWidget* parent) override;
    QJsonObject serialize() const override;
    void deserialize(const QJsonObject& data) override;
    dashboard::WidgetMetadata metadata() const override;

private:
    // member variables for persistent state go here
};
```

**Required boilerplate:**
- Inherit from both `QObject` and `dashboard::IWidget` (in that order)
- `Q_OBJECT` macro
- `Q_INTERFACES(dashboard::IWidget)`
- `Q_PLUGIN_METADATA(IID IWidget_iid FILE "your-plugin.json")`

### 4. Implement the class

```cpp
// MyWidget.cpp
#include "MyWidget.h"
#include <QLabel>

MyWidget::MyWidget(QObject* parent) : QObject(parent) {}

void MyWidget::initialize(dashboard::WidgetContext* /*context*/) {}

QWidget* MyWidget::createWidget(QWidget* parent) {
    return new QLabel("Hello, Dashboard!", parent);
}

QJsonObject MyWidget::serialize() const   { return {}; }
void MyWidget::deserialize(const QJsonObject&) {}

dashboard::WidgetMetadata MyWidget::metadata() const {
    return {
        .name        = "My Widget",
        .version     = "1.0.0",
        .author      = "You",
        .description = "A minimal example widget",
        .minSize     = QSize(100, 60),
        .maxSize     = QSize(400, 300),
        .defaultSize = QSize(200, 120),
    };
}
```

### 5. Write the CMakeLists.txt

Each widget is a self-contained CMake project:

```cmake
cmake_minimum_required(VERSION 3.21)
project(my-widget VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets)
include(GNUInstallDirs)

if(NOT TARGET widget-sdk)
    find_package(widget-sdk REQUIRED)
endif()

add_library(my-widget MODULE
    MyWidget.cpp
    MyWidget.h
)

target_link_libraries(my-widget PRIVATE Qt6::Widgets widget-sdk)
target_compile_definitions(my-widget PRIVATE DASHBOARD_WIDGET_LIBRARY)

set_target_properties(my-widget PROPERTIES
    LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/plugins
)

install(TARGETS my-widget
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}/dashboard/plugins
)
install(FILES my-widget.json
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/dashboard/plugins
)
```

If your widget makes HTTP requests, add `Network` to the `find_package` call and link it:

```cmake
find_package(Qt6 REQUIRED COMPONENTS Widgets Network)
...
target_link_libraries(my-widget PRIVATE Qt6::Widgets Qt6::Network widget-sdk)
```

### 6. Register in `widgets/CMakeLists.txt` (optional)

If you want the widget included in the convenience bundle, add one line:

```cmake
add_subdirectory(my-widget)
```

This is optional. The widget builds and installs correctly on its own without being part of the bundle.

### 7. Build

Build the widget as a standalone project (with `widget-sdk` already installed):

```sh
cmake -S my-widget -B build -DCMAKE_PREFIX_PATH=~/.local
cmake --build build --parallel
cmake --install build --prefix ~/.local
# installs to ~/.local/lib/dashboard/plugins/
```

The `.so` is placed in `build/plugins/` during the build. Install it so the host can discover it on the next launch.

---

## CMakeLists.txt Template

```cmake
cmake_minimum_required(VERSION 3.21)
project(YOUR-WIDGET-NAME VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets)  # add Network if needed
include(GNUInstallDirs)

if(NOT TARGET widget-sdk)
    find_package(widget-sdk REQUIRED)
endif()

add_library(YOUR-WIDGET-NAME MODULE
    YourWidget.cpp
    YourWidget.h
)

target_link_libraries(YOUR-WIDGET-NAME PRIVATE Qt6::Widgets widget-sdk)
target_compile_definitions(YOUR-WIDGET-NAME PRIVATE DASHBOARD_WIDGET_LIBRARY)

set_target_properties(YOUR-WIDGET-NAME PROPERTIES
    LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/plugins
)

install(TARGETS YOUR-WIDGET-NAME
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}/dashboard/plugins
)
install(FILES your-widget-name.json
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/dashboard/plugins
)
```

The `DASHBOARD_WIDGET_LIBRARY` definition switches the `DASHBOARD_EXPORT` macro (in `dashboard/Export.h`) from import to export mode. Define it for your widget target.

---

## Complete Example — Notes Widget

A widget where the user can type a note that persists across restarts.

**`widgets/notes/NotesWidget.h`**

```cpp
#pragma once

#include <dashboard/IWidget.h>
#include <QObject>
#include <QString>

class NotesWidget : public QObject, public dashboard::IWidget {
    Q_OBJECT
    Q_INTERFACES(dashboard::IWidget)
    Q_PLUGIN_METADATA(IID IWidget_iid FILE "notes.json")

public:
    explicit NotesWidget(QObject* parent = nullptr);

    void initialize(dashboard::WidgetContext* context) override;
    QWidget* createWidget(QWidget* parent) override;
    QJsonObject serialize() const override;
    void deserialize(const QJsonObject& data) override;
    dashboard::WidgetMetadata metadata() const override;

private:
    QString text_;
};
```

**`widgets/notes/NotesWidget.cpp`**

```cpp
#include "NotesWidget.h"

#include <QPlainTextEdit>

NotesWidget::NotesWidget(QObject* parent) : QObject(parent) {}

void NotesWidget::initialize(dashboard::WidgetContext* /*context*/) {}

QWidget* NotesWidget::createWidget(QWidget* parent) {
    auto* editor = new QPlainTextEdit(parent);
    editor->setPlaceholderText("Type a note...");
    editor->setPlainText(text_);

    // Keep text_ in sync so serialize() is always up to date
    QObject::connect(editor, &QPlainTextEdit::textChanged, editor, [this, editor]() {
        text_ = editor->toPlainText();
    });

    return editor;
}

QJsonObject NotesWidget::serialize() const {
    return {{"text", text_}};
}

void NotesWidget::deserialize(const QJsonObject& data) {
    // Runs before createWidget() — safe to set member variables only
    text_ = data["text"].toString();
}

dashboard::WidgetMetadata NotesWidget::metadata() const {
    return {
        .name        = "Notes",
        .version     = "1.0.0",
        .author      = "You",
        .description = "A simple sticky note",
        .minSize     = QSize(150, 100),
        .maxSize     = QSize(600, 800),
        .defaultSize = QSize(240, 200),
    };
}
```

**`widgets/notes/notes.json`**

```json
{
    "Keys": ["notes-widget"]
}
```

**`widgets/notes/CMakeLists.txt`**

```cmake
cmake_minimum_required(VERSION 3.21)
project(notes-widget VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets)
include(GNUInstallDirs)

if(NOT TARGET widget-sdk)
    find_package(widget-sdk REQUIRED)
endif()

add_library(notes-widget MODULE
    NotesWidget.cpp
    NotesWidget.h
)

target_link_libraries(notes-widget PRIVATE Qt6::Widgets widget-sdk)
target_compile_definitions(notes-widget PRIVATE DASHBOARD_WIDGET_LIBRARY)

set_target_properties(notes-widget PROPERTIES
    LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/plugins
)

install(TARGETS notes-widget
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}/dashboard/plugins
)
install(FILES notes.json
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/dashboard/plugins
)
```

---

## Built-in Widget Reference

The widgets shipped with the application are good references for progressively more complex patterns:

| Widget | Source | Pattern |
|---|---|---|
| **Clock** | `widgets/clock/` | Minimal — single `QLabel` updated by a `QTimer` |
| **Calendar** | `widgets/calendar/` | Wrapping an existing Qt widget (`QCalendarWidget`) with custom styling |
| **Todo** | `widgets/todo/` | Compound widget with mutable list state; full `serialize`/`deserialize` |
| **Notes** | `widgets/notes/` | `QPlainTextEdit` with live member sync; minimal persistence pattern |
| **Pomodoro** | `widgets/pomodoro/` | Timer state machine with `serialize`/`deserialize` for pause/resume across restarts |
| **Countdown** | `widgets/countdown/` | Date-targeting countdown with configurable label; persistence via `serialize`/`deserialize` |
| **Links** | `widgets/links/` | Editable list of URL bookmarks; `QDesktopServices::openUrl` for launch |
| **AI Chat** | `widgets/ai-chat/` | HTTP to OpenAI API via `QNetworkAccessManager`; API key stored in `serialize`/`deserialize` |
| **Weather** | `widgets/weather/` | Two-step async HTTP (geocoding → forecast) with `QNetworkAccessManager`; coord caching via `serialize`/`deserialize` |
| **System Status** | `widgets/system-status/` | Linux `/proc` data sources (`/proc/stat`, `/proc/meminfo`, `QStorageInfo`), delta sampling |
| **Htop** | `widgets/htop/` | Per-core CPU grid, memory bars, process table; internal display class with `QGridLayout` |
| **Log Tail** | `widgets/logtail/` | File watching via `QFileSystemWatcher`; `journalctl -f` via `QProcess`; in-widget config dialog |

---

## Important Constraints and Gotchas

### One instance per plugin

The host loads each plugin file once and holds a single `IWidget*` instance. If a user adds the same widget type twice, `createWidget()` is called twice on that one instance. This means:

- Member variables are **shared** across all instances of the same widget type
- Design your widget so that `createWidget()` reads member state (set by `deserialize()`) and does not assume it is the first call
- If your widget needs truly independent instances, keep your state entirely within the `QWidget` subclass returned by `createWidget()` (see the `WeatherDisplay` pattern in `widgets/weather/`)

### `deserialize()` runs before `createWidget()`

On launch, the order is always:

```
deserialize(savedData)   ← restore member variables here
     ↓
createWidget(parent)     ← member variables are ready; use them to build UI
```

Do not access or modify any `QWidget` pointers inside `deserialize()` — they don't exist yet. Only update member variables.

### Keep member variables in sync with live UI

`serialize()` can be called at any time (on close, on resize, or when another widget is removed). If the user has interacted with your widget, those changes must be reflected in your member variables. Connect UI signals to update members immediately, not lazily.

### Styling

The host applies a global dark stylesheet to the entire application. Your widgets inherit this automatically. For widget-specific overrides, set stylesheets on your root widget with `setStyleSheet()`. Use `"QWidget { background: transparent; }"` on the root if you want the host's card background to show through.

### `Q_OBJECT` in `.cpp` files

If you define a `QObject` subclass inside a `.cpp` file (a common pattern for internal display widgets), add the following line at the bottom of that `.cpp` file so MOC processes it:

```cpp
#include "YourWidget.moc"
```

### Qt modules beyond Widgets

The `widget-sdk` interface library links `Qt6::Widgets` for you. If you need additional Qt modules (e.g. `Qt6::Network` for HTTP), link them explicitly in your `CMakeLists.txt`:

```cmake
target_link_libraries(my-widget PRIVATE Qt6::Widgets Qt6::Network widget-sdk)
```

### Platform

This build targets **Linux only**. All system APIs (`/proc/stat`, `/proc/meminfo`, `/proc/net/dev`, `sysconf()`, `journalctl`) are Linux-specific and used directly without `#ifdef` guards.
