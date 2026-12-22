package com.alad1nks.startkmp.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.v2.runDesktopComposeUiTest
import com.alad1nks.startkmp.feature.settings.SettingsState
import com.alad1nks.startkmp.navigation.Navigator
import com.alad1nks.startkmp.navigation.Route
import com.alad1nks.startkmp.navigation.Section
import com.alad1nks.startkmp.navigation.rememberNavigator
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotSame

@OptIn(ExperimentalTestApi::class)
class NavigationTest {
    @Test
    fun compact() = checkNavigation(599, "bar")

    @Test
    fun wide() = checkNavigation(600, "rail")

    private fun checkNavigation(width: Int, menu: String) =
        runDesktopComposeUiTest(width = width, height = 640) {
            var mounted by mutableStateOf(true)
            lateinit var navigator: Navigator
            setContent {
                val holder = rememberSaveableStateHolder()
                if (mounted) {
                    holder.SaveableStateProvider("app") {
                        navigator = rememberNavigator()
                        AppContent(
                            navigator = navigator,
                            state = SettingsState(),
                            version = "1.0.0",
                            platform = "Desktop",
                            systemDark = false,
                            onThemeSelected = {},
                            onLanguageSelected = {},
                        )
                    }
                }
            }
            onNodeWithTag(menu).assertExists()
            onNodeWithTag("nav-home").assertIsSelected()
            onNodeWithTag("nav-settings").performClick().assertIsSelected()
            onNodeWithText("1.0.0").assertExists()
            onNodeWithTag("nav-home").performClick().assertIsSelected()
            onNodeWithText("1.0.0").assertDoesNotExist()
            onNodeWithTag("open-about").performClick()
            onNodeWithText("1.0.0").assertIsDisplayed()
            val original = runOnIdle { navigator }
            runOnIdle { mounted = false }
            onNodeWithTag(menu).assertDoesNotExist()
            runOnIdle { mounted = true }
            onNodeWithTag("nav-settings").assertIsSelected()
            onNodeWithText("1.0.0").assertIsDisplayed()
            runOnIdle {
                assertNotSame(original, navigator)
                assertEquals(Route.Settings(Section.About), navigator.current)
                navigator.goBack()
            }
            onNodeWithTag("nav-home").assertIsSelected()
        }
}
