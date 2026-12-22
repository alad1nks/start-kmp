package com.alad1nks.startkmp.core.storage.js

import kotlinx.browser.window
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.promise
import org.w3c.dom.Storage
import org.w3c.dom.StorageEvent
import org.w3c.dom.StorageEventInit
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class AppPreferencesTest {
    @Test
    fun blockedStorageRetainsChangesUntilTheTabCloses() =
        MainScope().promise {
            val preferences = AppPreferencesImpl { error("Storage disabled") }
            try {
                assertNull(preferences.getString("locale").first())
                preferences.setString("locale", "kk")
                preferences.setBoolean("theme", false)
                assertEquals("kk", preferences.getString("locale").first())
                assertEquals(false, preferences.getBoolean("theme").first())
                preferences.setBoolean("theme", null)
                assertNull(preferences.getBoolean("theme").first())
            } finally {
                preferences.close()
            }
        }

    @Test
    fun restoresWritesAndFollowsOtherTabs() =
        MainScope().promise {
            val storage = window.localStorage
            val preferences = AppPreferencesImpl()
            val theme = "test.theme"
            val locale = "test.locale"
            try {
                storage.setItem(theme, "invalid")
                val dark = preferences.getBoolean(theme)
                assertNull(dark.first())
                preferences.setBoolean(theme, true)
                preferences.setString(locale, "ru")
                assertEquals("true", storage.getItem(theme))
                assertEquals("ru", storage.getItem(locale))
                assertEquals(true, dark.first())

                storage.setItem(theme, "false")
                notify(window.sessionStorage, theme)
                assertEquals(true, dark.first())
                notify(storage, theme)
                assertEquals(false, dark.first())
                storage.removeItem(theme)
                notify(storage, theme)
                assertNull(dark.first())

                preferences.setBoolean(theme, false)
                preferences.setBoolean(theme, null)
                assertNull(storage.getItem(theme))
                storage.removeItem(locale)
                notify(storage, null)
                assertNull(preferences.getString(locale).first())

                preferences.close()
                storage.setItem(theme, "true")
                notify(storage, theme)
                assertNull(dark.first())
            } finally {
                preferences.close()
                storage.removeItem(theme)
                storage.removeItem(locale)
            }
        }

    private fun notify(storage: Storage, key: String?) {
        window.dispatchEvent(StorageEvent("storage", StorageEventInit(key = key, storageArea = storage)))
    }
}
