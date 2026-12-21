package com.alad1nks.startkmp.resources

import kotlinx.coroutines.runBlocking
import org.jetbrains.compose.resources.getString
import kotlin.test.Test
import kotlin.test.assertEquals

class AppResourceTest {
    @Test
    fun loadsExplicitTranslationsAndFallsBackToEnglish() =
        runBlocking {
            val title = Res.string.settings
            assertEquals("Settings", getString(title.localized("en")))
            assertEquals("Настройки", getString(title.localized("ru")))
            assertEquals("Баптаулар", getString(title.localized("kk")))
            assertEquals("Settings", getString(title.localized("fr")))
            assertEquals("Қазақша", getString(Res.string.language_kk.localized("ru")))
        }
}
