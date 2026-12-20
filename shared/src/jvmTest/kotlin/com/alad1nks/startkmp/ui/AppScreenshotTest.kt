package com.alad1nks.startkmp.ui

import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.v2.runDesktopComposeUiTest
import com.alad1nks.startkmp.feature.designsystem.theme.AppTheme
import org.junit.Assume.assumeTrue
import java.awt.image.BufferedImage
import java.io.File
import javax.imageio.ImageIO
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

@OptIn(ExperimentalTestApi::class)
class AppScreenshotTest {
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
            verifyScreenshot("$theme-$state.png", captureToImage())
        }
    }

    private fun verifyScreenshot(name: String, image: ImageBitmap) {
        val actual = File("build/screenshots", name)
        actual.parentFile.mkdirs()
        val pixels = IntArray(image.width * image.height)
        image.readPixels(pixels)
        val bitmap = BufferedImage(image.width, image.height, BufferedImage.TYPE_INT_ARGB)
        bitmap.setRGB(0, 0, image.width, image.height, pixels, 0, image.width)
        ImageIO.write(bitmap, "png", actual)

        val baseline = File("src/jvmTest/screenshots", name)
        assertTrue(baseline.isFile, "Missing $baseline. Review the screenshots artifact in GitHub Actions.")
        val expected = ImageIO.read(baseline)
        assertEquals(expected.width, image.width, "$name width")
        assertEquals(expected.height, image.height, "$name height")
        val reference = expected.getRGB(0, 0, image.width, image.height, null, 0, image.width)
        val changed = pixels.indices.count { pixels[it] != reference[it] }
        assertEquals(0, changed, "$name changed pixels. Review the screenshots artifact in GitHub Actions.")
    }
}
