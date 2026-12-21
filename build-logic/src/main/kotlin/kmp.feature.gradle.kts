plugins {
    id("kmp.library")
    id("kmp.compose")
}

kotlin {
    js {
        browser()
    }
}
