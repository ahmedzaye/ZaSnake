package com.ahmedzayed.zasnake.platform

import org.junit.Assert.assertEquals
import org.junit.Test

class PlayGamesAccountPolicyTest {
    @Test fun samePlayer_doesNotRestartOrRebind() {
        assertEquals(ProfileAuthAction.USE_ACTIVE, profileAuthAction("player-A", "player-A"))
    }

    @Test fun switchToOtherPlayer_requiresSafeProfileCheckpoint() {
        assertEquals(ProfileAuthAction.PREPARE_SWITCH, profileAuthAction("player-A", "player-B"))
    }

    @Test fun switchBackToOriginalPlayer_isAllowed() {
        assertEquals(ProfileAuthAction.PREPARE_SWITCH, profileAuthAction("player-B", "player-A"))
    }

    @Test fun firstAuthenticatedPlayer_requiresGuestMigrationBeforeBinding() {
        assertEquals(ProfileAuthAction.PREPARE_SWITCH, profileAuthAction(null, "player-A"))
    }

    @Test(expected = IllegalArgumentException::class)
    fun emptyPlayerCannotBeBound() {
        profileAuthAction("player-A", "")
    }
}
