// Copyright (C) 2026 Sean Moon
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License
// along with this program.  If not, see <https://www.gnu.org/licenses/>.

#pragma once

#include <dashboard/Export.h>
#include <dashboard/WidgetContext.h>
#include <dashboard/WidgetMetadata.h>

#include <QJsonObject>
#include <QWidget>
#include <QtPlugin>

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

}  // namespace dashboard

#define IWidget_iid "com.dashboard.IWidget/1.0"
Q_DECLARE_INTERFACE(dashboard::IWidget, IWidget_iid)
