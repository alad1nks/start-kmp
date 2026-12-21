package com.alad1nks.startkmp.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.v2.runDesktopComposeUiTest
import com.alad1nks.startkmp.feature.settings.SettingsState
import com.alad1nks.startkmp.navigation.Navigator
import com.alad1nks.startkmp.navigation.Route
import com.dropbox.differ.SimpleImageComparator
import com.github.takahirom.roborazzi.RoborazziOptions
import io.github.takahirom.roborazzi.captureRoboImage
import org.junit.Assume.assumeTrue
import kotlin.test.Test

@OptIn(ExperimentalTestApi::class)
class AppScreenshotTest {
    // Roborazzi has separate tolerances for the number of pixels and the color of each pixel.
    private val strictComparison =
        RoborazziOptions.CompareOptions(
            changeThreshold = 0F,
            imageComparator = SimpleImageComparator(maxDistance = 0F),
        )

    @Test
    fun systemLight() =
        checkScreen("system-light") {
            onNodeWithTag("nav-settings").assertTextEquals("Settings")
            onNodeWithText("Appearance").assertExists()
        }

    @Test
    fun darkRussian() =
        checkScreen("dark-ru") {
            onNodeWithText("Dark").performClick()
            onNodeWithText("Русский").performClick()
            onNodeWithTag("nav-settings").assertTextEquals("Настройки")
            onNodeWithText("Тёмная").assertIsSelected()
            onNodeWithText("Русский").assertIsSelected()
        }

    @Test
    fun lightKazakhWide() =
        checkScreen("light-kk-wide", width = 960, systemDark = true) {
            onNodeWithText("Light").performClick()
            onNodeWithText("Қазақша").performClick()
            onNodeWithTag("nav-settings").assertTextEquals("Баптаулар")
            onNodeWithText("Ашық").assertIsSelected()
            onNodeWithText("Қазақша").assertIsSelected()
        }

    @Test
    fun restoreSystemDark() =
        checkScreen("system-dark", systemDark = true) {
            onNodeWithText("Light").performClick()
            onNodeWithText("Русский").performClick()
            onNodeWithText("Системная").performClick()
            onNodeWithText("Системная").assertIsSelected()
            onNodeWithText("Системный").performClick()
            onNodeWithTag("nav-settings").assertTextEquals("Settings")
        }

    @Test
    fun homeCompact() =
        checkScreen("compact", start = Route.Home) {
            onNodeWithTag("bar").assertExists()
        }

    @Test
    fun homeWide() =
        checkScreen("wide", width = 960, systemDark = true, start = Route.Home) {
            onNodeWithTag("rail").assertExists()
        }

    private fun checkScreen(
        name: String,
        width: Int = 360,
        systemDark: Boolean = false,
        start: Route = Route.Settings(),
        interact: ComposeUiTest.() -> Unit,
    ) {
        assumeTrue("Screenshots run only in GitHub Actions", System.getenv("GITHUB_ACTIONS") == "true")
        runDesktopComposeUiTest(width = width, height = 640) {
            var state by mutableStateOf(SettingsState())
            val navigator = Navigator().apply { navigate(start) }
            setContent {
                AppContent(
                    navigator = navigator,
                    state = state,
                    version = "1.0.0",
                    platform = "Desktop · Java 21",
                    systemDark = systemDark,
                    systemLanguage = "en",
                    onThemeSelected = { state = state.copy(darkTheme = it) },
                    onLanguageSelected = { state = state.copy(language = it) },
                )
            }
            interact()
            if (start is Route.Settings) onNodeWithText("1.0.0").assertExists()
            onNodeWithTag("nav-${start.path}").assertIsSelected()
            mainClock.advanceTimeBy(1_000)
            waitForIdle()
            captureToImage().captureRoboImage(
                filePath = "src/jvmTest/screenshots/${start.path}-$name.png",
                roborazziOptions = RoborazziOptions(compareOptions = strictComparison),
            )
        }
    }
}
