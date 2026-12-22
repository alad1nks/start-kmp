package com.alad1nks.startkmp.navigation

import androidx.compose.runtime.saveable.SaverScope
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull

class NavigatorTest {
    private val navigator = Navigator()

    @Test
    fun repeatedSelectionAndChangingSectionKeepOneHomeRoot() {
        assertEquals(listOf(Route.Home), navigator.backStack)
        repeat(2) { navigator.navigate(Route.Settings()) }
        assertEquals(listOf(Route.Home, Route.Settings()), navigator.backStack)
        navigator.openLink("com.alad1nks.startkmp://settings/about")
        assertEquals(listOf(Route.Home, Route.Settings(Section.About)), navigator.backStack)
        repeat(2) { navigator.goBack() }
        assertEquals(listOf(Route.Home), navigator.backStack)
    }

    @Test
    fun invalidLinksDoNotChangeAnOpenScreen() {
        navigator.openLink("com.alad1nks.startkmp://settings")
        for (invalid in listOf("other://home", "home", "com.alad1nks.startkmp://settings/bad", "https://home")) {
            navigator.openLink(invalid)
            assertEquals(Route.Settings(), navigator.current)
        }
        navigator.openLink("com.alad1nks.startkmp://home")
        assertEquals(Route.Home, navigator.current)
        assertNull(parsePath("settings/about?unknown"))
    }

    @Test
    fun restoreRoundTripsAllArgumentsAndFallsBackForObsoletePaths() {
        for (route in listOf(Route.Home, Route.Settings(), Route.Settings(Section.About))) {
            navigator.navigate(route)
            val saved = with(Navigator.saver) { SaverScope { true }.save(navigator) }
            val restored = assertNotNull(Navigator.saver.restore(assertNotNull(saved)))
            assertEquals(navigator.backStack, restored.backStack)
        }
        assertEquals(Route.Home, Navigator.saver.restore("removed")?.current)
    }
}
