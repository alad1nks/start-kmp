package com.alad1nks.startkmp.navigation

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.navigation3.runtime.NavKey

internal sealed interface Route : NavKey {
    val path: String

    data object Home : Route {
        override val path = "home"
    }

    data class Settings(val section: Section = Section.Appearance) : Route {
        override val path: String
            get() =
                when (section) {
                    Section.Appearance -> "settings"
                    Section.About -> "settings/about"
                }
    }
}

internal enum class Section { Appearance, About }

private const val SCHEME = "com.alad1nks.startkmp://"

internal fun parsePath(path: String): Route? =
    when (path) {
        "home" -> Route.Home
        "settings" -> Route.Settings()
        "settings/about" -> Route.Settings(Section.About)
        else -> null
    }

class Navigator {
    internal var current by mutableStateOf<Route>(Route.Home)
        private set

    // There are only two top-level destinations. Home always anchors the stack.
    internal val backStack: List<Route>
        get() = if (current == Route.Home) listOf(Route.Home) else listOf(Route.Home, current)

    internal fun navigate(route: Route) {
        current = route
    }

    internal fun goBack() {
        navigate(Route.Home)
    }

    fun openLink(url: String) {
        if (url.startsWith(SCHEME)) {
            parsePath(url.removePrefix(SCHEME))?.let(::navigate)
        }
    }

    internal companion object {
        val saver =
            Saver<Navigator, String>(
                save = { it.current.path },
                restore = { path -> Navigator().apply { navigate(parsePath(path) ?: Route.Home) } },
            )
    }
}

@Composable
fun rememberNavigator(initialLink: String? = null): Navigator =
    rememberSaveable(saver = Navigator.saver) {
        Navigator().apply { initialLink?.let(::openLink) }
    }
