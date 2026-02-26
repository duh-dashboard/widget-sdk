#!/usr/bin/env python3

# Copyright (C) 2026 Sean Moon
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""Scaffold a new Dashboard widget plugin."""

import sys
import os
import re


def to_kebab(name: str) -> str:
    """Normalize any naming convention to kebab-case."""
    # Insert hyphens before uppercase letters (handles PascalCase/camelCase)
    name = re.sub(r'([A-Z])', r'-\1', name)
    # Replace spaces and underscores with hyphens
    name = re.sub(r'[\s_]+', '-', name)
    # Collapse multiple hyphens and strip
    return re.sub(r'-+', '-', name).strip('-').lower()


def to_pascal(kebab: str) -> str:
    return ''.join(word.capitalize() for word in kebab.split('-'))


def to_display(kebab: str) -> str:
    return ' '.join(word.capitalize() for word in kebab.split('-'))


def generate_header(class_name: str, json_file: str) -> str:
    return f"""\
#pragma once

#include <dashboard/IWidget.h>

#include <QObject>

class {class_name} : public QObject, public dashboard::IWidget {{
    Q_OBJECT
    Q_INTERFACES(dashboard::IWidget)
    Q_PLUGIN_METADATA(IID IWidget_iid FILE "{json_file}")

public:
    explicit {class_name}(QObject* parent = nullptr);

    void initialize(dashboard::WidgetContext* context) override;
    QWidget* createWidget(QWidget* parent) override;
    QJsonObject serialize() const override;
    void deserialize(const QJsonObject& data) override;
    dashboard::WidgetMetadata metadata() const override;

private:
    dashboard::WidgetContext* context_ = nullptr;
}};
"""


def generate_source(class_name: str, display_name: str) -> str:
    return f"""\
#include "{class_name}.h"

#include <QLabel>

{class_name}::{class_name}(QObject* parent)
    : QObject(parent)
{{}}

void {class_name}::initialize(dashboard::WidgetContext* context)
{{
    context_ = context;
}}

QWidget* {class_name}::createWidget(QWidget* parent)
{{
    auto* label = new QLabel("{display_name}", parent);
    label->setAlignment(Qt::AlignCenter);
    return label;
}}

QJsonObject {class_name}::serialize() const
{{
    return {{}};
}}

void {class_name}::deserialize(const QJsonObject& /*data*/) {{}}

dashboard::WidgetMetadata {class_name}::metadata() const
{{
    return {{
        .name        = "{display_name}",
        .version     = "1.0.0",
        .author      = "",
        .description = "",
        .minSize     = QSize(100, 100),
        .maxSize     = QSize(800, 600),
        .defaultSize = QSize(200, 200),
    }};
}}
"""


def generate_json(target: str) -> str:
    return f'{{\n    "Keys": ["{target}"]\n}}\n'


def generate_cmake(name: str, class_name: str) -> str:
    target = f"{name}-widget"
    json_file = f"{name}.json"
    return f"""\
cmake_minimum_required(VERSION 3.21)
project({target} VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets)
include(GNUInstallDirs)

if(NOT TARGET widget-sdk)
    find_package(widget-sdk REQUIRED)
endif()

add_library({target} MODULE
    {class_name}.cpp
    {class_name}.h
)

target_link_libraries({target} PRIVATE Qt6::Widgets widget-sdk)
target_compile_definitions({target} PRIVATE DASHBOARD_WIDGET_LIBRARY)

set_target_properties({target} PROPERTIES
    LIBRARY_OUTPUT_DIRECTORY ${{CMAKE_BINARY_DIR}}/plugins
)

install(TARGETS {target}
    LIBRARY DESTINATION ${{CMAKE_INSTALL_LIBDIR}}/dashboard/plugins
)
install(FILES {json_file}
    DESTINATION ${{CMAKE_INSTALL_LIBDIR}}/dashboard/plugins
)
"""


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print("Usage: create-widget.py <name> [output-dir]")
        print()
        print("  name        Widget name in any format:")
        print("              my-feature, MyFeature, my_feature, 'my feature'")
        print("  output-dir  Where to create the widget folder (default: current directory)")
        print()
        print("Examples:")
        print("  python3 create-widget.py my-feature ../widgets")
        print("  python3 create-widget.py StockTicker")
        sys.exit(0 if '-h' in sys.argv or '--help' in sys.argv else 1)

    raw_name = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else os.getcwd()

    name = to_kebab(raw_name)
    if not name:
        print(f"error: could not derive a valid name from '{raw_name}'", file=sys.stderr)
        sys.exit(1)

    class_name  = to_pascal(name) + "Widget"
    display_name = to_display(name)
    target      = f"{name}-widget"
    json_file   = f"{name}.json"

    widget_dir = os.path.join(output_dir, name)
    if os.path.exists(widget_dir):
        print(f"error: '{widget_dir}' already exists", file=sys.stderr)
        sys.exit(1)

    os.makedirs(widget_dir)

    files = {
        f"{class_name}.h":   generate_header(class_name, json_file),
        f"{class_name}.cpp": generate_source(class_name, display_name),
        json_file:           generate_json(target),
        "CMakeLists.txt":    generate_cmake(name, class_name),
    }

    for filename, content in files.items():
        path = os.path.join(widget_dir, filename)
        with open(path, 'w') as f:
            f.write(content)
        print(f"  created  {os.path.join(name, filename)}")

    print(f"""
Widget '{display_name}' scaffolded in {widget_dir}

Build standalone:
    cmake -S {widget_dir} -B {widget_dir}/build -DCMAKE_PREFIX_PATH=~/.local
    cmake --build {widget_dir}/build
    cmake --install {widget_dir}/build --prefix ~/.local

To also include in the widgets bundle, add to widgets/CMakeLists.txt:
    add_subdirectory({name})
""")


if __name__ == "__main__":
    main()
