package com.alad1nks.startkmp.ui

import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.v2.runDesktopComposeUiTest
import com.alad1nks.startkmp.feature.designsystem.theme.AppTheme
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
    fun lightCollapsed() = checkScreen(dark = false, expanded = false)

    @Test
    fun lightExpanded() = checkScreen(dark = false, expanded = true)

    @Test
    fun darkCollapsed() = checkScreen(dark = true, expanded = false)

    @Test
    fun darkExpanded() = checkScreen(dark = true, expanded = true)

    private fun checkScreen(dark: Boolean, expanded: Boolean) {
        assumeTrue("Screenshots run only in GitHub Actions", System.getenv("GITHUB_ACTIONS") == "true")
        val theme = if (dark) "dark" else "light"
        val state = if (expanded) "expanded" else "collapsed"
        runDesktopComposeUiTest(width = 360, height = 640) {
            setContent {
                AppTheme(darkTheme = dark) {
                    AppContent { "Hello, Java 21!" }
                }
            }
            if (expanded) {
                onNodeWithText("Click me!").performClick()
                onNodeWithText("Compose: Hello, Java 21!").assertExists()
            }
            captureToImage().captureRoboImage(
                filePath = "src/jvmTest/screenshots/$theme-$state.png",
                roborazziOptions = RoborazziOptions(compareOptions = strictComparison),
            )
        }
    }
}
