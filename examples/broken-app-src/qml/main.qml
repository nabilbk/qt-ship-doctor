import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "components"

ApplicationWindow {
    visible: true
    title: qsTr("Invoice Viewer")
    ColumnLayout {
        Header { }
        Image { source: "images/logo.svg" }
    }
}
