package com.alad1nks.startkmp.navigation

import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.remember
import kotlinx.browser.window
import org.w3c.dom.events.Event

private fun browserRoute(): Route =
    parsePath(window.location.hash.removePrefix("#/")) ?: Route.Home

@Composable
fun rememberBrowserNavigator(): Navigator {
    val navigator = remember { Navigator().apply { navigate(browserRoute()) } }
    DisposableEffect(navigator) {
        val restore: (Event) -> Unit = { navigator.navigate(browserRoute()) }
        window.addEventListener("popstate", restore)
        window.addEventListener("hashchange", restore)
        onDispose {
            window.removeEventListener("popstate", restore)
            window.removeEventListener("hashchange", restore)
        }
    }
    val current = navigator.current
    SideEffect {
        // A browser traversal has already updated the location. Only app actions need a new entry.
        if (current != browserRoute()) {
            window.history.pushState(null, "", "#/${current.path}")
        }
    }
    return navigator
}
