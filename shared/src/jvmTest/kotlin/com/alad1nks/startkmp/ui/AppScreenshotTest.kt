package com.alad1nks.startkmp.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.v2.runDesktopComposeUiTest
import com.alad1nks.startkmp.feature.settings.SettingsState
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
            onNodeWithText("Settings").assertExists()
            onNodeWithText("Appearance").assertExists()
        }

    @Test
    fun darkRussian() =
        checkScreen("dark-ru") {
            onNodeWithText("Dark").performClick()
            onNodeWithText("Русский").performClick()
            onNodeWithText("Настройки").assertExists()
            onNodeWithText("Тёмная").assertIsSelected()
            onNodeWithText("Русский").assertIsSelected()
        }

    @Test
    fun lightKazakhWide() =
        checkScreen("light-kk-wide", width = 960, systemDark = true) {
            onNodeWithText("Light").performClick()
            onNodeWithText("Қазақша").performClick()
            onNodeWithText("Баптаулар").assertExists()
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
            onNodeWithText("Settings").assertExists()
        }

    private fun checkScreen(
        name: String,
        width: Int = 360,
        systemDark: Boolean = false,
        interact: ComposeUiTest.() -> Unit,
    ) {
        assumeTrue("Screenshots run only in GitHub Actions", System.getenv("GITHUB_ACTIONS") == "true")
        runDesktopComposeUiTest(width = width, height = 640) {
            var state by mutableStateOf(SettingsState())
            setContent {
                AppContent(
                    state = state,
                    version = "1.0.0",
                    platform = "Desktop · Java 21",
                    systemDark = systemDark,
                    systemLanguage = "en",
                    onThemeSelected = { state = state.copy(themeMode = it) },
                    onLanguageSelected = { state = state.copy(language = it) },
                )
            }
            interact()
            onNodeWithText("1.0.0").assertExists()
            mainClock.advanceTimeBy(1_000)
            waitForIdle()
            captureToImage().captureRoboImage(
                filePath = "src/jvmTest/screenshots/settings-$name.png",
                roborazziOptions = RoborazziOptions(compareOptions = strictComparison),
            )
        }
    }
}
