package com.alad1nks.startkmp.ui

import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.navigation3.runtime.entryProvider
import androidx.navigation3.ui.NavDisplay
import com.alad1nks.startkmp.feature.settings.SettingsState
import com.alad1nks.startkmp.navigation.Navigator
import com.alad1nks.startkmp.navigation.Route
import com.alad1nks.startkmp.navigation.Section
import com.alad1nks.startkmp.resources.Res
import com.alad1nks.startkmp.resources.appString
import com.alad1nks.startkmp.resources.home
import com.alad1nks.startkmp.resources.settings
import org.jetbrains.compose.resources.StringResource

@Composable
internal fun NavigationShell(
    navigator: Navigator,
    state: SettingsState,
    settings: @Composable (Section) -> Unit,
) {
    Surface(Modifier.fillMaxSize()) {
        BoxWithConstraints(Modifier.safeDrawingPadding()) {
            val rail = maxWidth >= 600.dp
            Row {
                if (rail) {
                    NavigationRail(Modifier.testTag("rail").widthIn(min = 96.dp)) {
                        Destinations(navigator)
                    }
                }
                Column(Modifier.weight(1f)) {
                    NavDisplay(
                        modifier = Modifier.weight(1f),
                        backStack = navigator.backStack,
                        onBack = navigator::goBack,
                        entryProvider =
                            entryProvider {
                                entry<Route.Home> {
                                    HomeScreen(state) { navigator.navigate(Route.Settings(it)) }
                                }
                                entry<Route.Settings> { settings(it.section) }
                            },
                    )
                    if (!rail) {
                        NavigationBar(Modifier.testTag("bar")) {
                            Destinations(navigator, row = this)
                        }
                    }
                }
            }
        }
    }
}

private enum class Destination(val route: Route, val title: StringResource, val icon: ImageVector) {
    Home(Route.Home, Res.string.home, Icons.Default.Home),
    Settings(Route.Settings(), Res.string.settings, Icons.Default.Settings),
}

@Composable
private fun Destinations(navigator: Navigator, row: RowScope? = null) {
    for (item in Destination.entries) {
        val selected = item.route::class == navigator.current::class
        val icon: @Composable () -> Unit = { Icon(item.icon, contentDescription = null) }
        val label: @Composable () -> Unit = { Text(appString(item.title)) }
        val modifier = Modifier.testTag("nav-${item.route.path}")
        val click = { navigator.navigate(item.route) }
        if (row == null) {
            NavigationRailItem(selected, click, icon, modifier, label = label)
        } else {
            row.NavigationBarItem(selected, click, icon, modifier, label = label)
        }
    }
}
