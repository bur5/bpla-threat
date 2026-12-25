package com.bpla.threat.shelter;

/** Виды укрытий в деревнях. */
public enum ShelterKind {
    /** Большое убежище посреди деревни: бетонный вход, подземный зал, медпункт, генератор, детский уголок. */
    BIG("big"),
    /** Погреб возле частного дома. */
    CELLAR("cellar");

    public final String file;

    ShelterKind(String file) {
        this.file = file;
    }

    static ShelterKind byName(String s) {
        for (ShelterKind k : values()) if (k.file.equals(s)) return k;
        return CELLAR;
    }
}
