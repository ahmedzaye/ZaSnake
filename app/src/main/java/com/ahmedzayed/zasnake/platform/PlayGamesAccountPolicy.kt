package com.ahmedzayed.zasnake.platform

/** A known player can return later; only the same active player skips checkpointing. */
internal enum class ProfileAuthAction { USE_ACTIVE, PREPARE_SWITCH }

/** Never infer a Play Games player from an email or a locally edited birthdate. */
internal fun profileAuthAction(boundPlayerId: String?, observedPlayerId: String): ProfileAuthAction {
    require(observedPlayerId.isNotBlank() && observedPlayerId.length <= 256) {
        "invalid_pgs_player"
    }
    return if (boundPlayerId == observedPlayerId) ProfileAuthAction.USE_ACTIVE
    else ProfileAuthAction.PREPARE_SWITCH
}
