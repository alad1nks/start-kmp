package com.alad1nks.startkmp.core.domain

import com.alad1nks.startkmp.core.model.ThemeMode

interface SetDarkTheme {
    suspend operator fun invoke(value: ThemeMode)
}
