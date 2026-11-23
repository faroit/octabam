| stepjump.s -- STEP JUMP: hold a trig key and the sequencer repeats that
| step, on every selected track, in time (the Korg volca beats' STEP JUMP).
|
| CUE + PAGE switches the mode on and off. While it is on the trig keys are
| ours (an input layer on top of the stock ones): a held key is the step the
| selected tracks play at each of their steps; several held keys are played
| in turn, lowest first. FUNC + trig n takes track n (1..8 audio, 9..16 =
| MIDI 1..8) out of the selection or back in. CUE + trig 1 / 2 / 3 picks what
| the last key up does: each track back where it would have been (its true
| position never stopped counting; the default), on from the step it is
| playing (the volca's), or to the pattern's first step.
|
| The play step 0x800064d0[t] (audio t = 0..7, MIDI 8..15) IS the track's
| position (modules/page-loop/pageloop.s: the tick adds one per step and
| clears it at the track's length; every reader uses it). The two hooks sit
| on the tick's compare of the new step with the length, after stock has
| stored step + 1:
|
|   audio 0x400a3d88   mvzb d1,d1 / mvsb d0,d0 / cmpl d1,d0   (bgt 0x400a3dae)
|   MIDI  0x400a3ea8   the same three                         (bgt 0x400a3eca)
|
| d0 = the track's length, d1 = the step stock just stored, d3 = the track.
| For a track we moved, sj_true[t] keeps the position it would have and
| sj_last[t] the step we stored; the length compare runs on the true one, so
| the pattern's end (0x400a536c) is stock's. A step that is not sj_last + 1
| was put there by someone else (transport start, a resync, a pattern
| change): it becomes the true position.
|
| Tick context (sj_step, sj_pick): our own .data and the step bytes only, no
| UI or kernel calls. sj_toggle and sj_key are key handlers.

        .set    STEP,       0x800064d0  | next step per track (16 bytes)
        .set    TRANSPORT,  0x800065b8  | long: 1 while the transport runs
        .set    STEPPAGE,   0x460d174c  | long: the trig page's first step (0 16 32 48)
        .set    KEYROWS,    0x46100b18  | the panel parser's row states (8 bytes)
        .set    TOAST,      0x4005a2b8  | (string, duration): key handlers only
        .set    LPUSH,      0x40031494  | (layer): register an input layer
        .set    LPOP,       0x4003146c  | (layer): unregister it
        .set    A_NOWRAP,   0x400a3dae
        .set    A_WRAP,     0x400a3d90  | stock clears the step, then the end call
        .set    A_WRAPPED,  0x400a3d96  | the end call only
        .set    M_NOWRAP,   0x400a3eca
        .set    M_WRAP,     0x400a3eb0
        .set    M_WRAPPED,  0x400a3eb2
        .set    T_TRUE,     16          | sj_true - sj_last
        .set    T_IDX,      32          | sj_idx - sj_last
        .set    T_LEN,      48          | sj_len - sj_last

        .text
        .globl  sj_step_a, sj_step_m, sj_toggle, sj_key, SJ_CUE_KEYS
        .globl  sj_mode, sj_held, sj_tracks, sj_disp, sj_base, sj_rel, sj_last, sj_true

| ---- 0x400a3d88: audio. a1 = &step[d3], d3 = 0..7 --------------------------
| d0, d1, a0 and a1 are dead after the compare on every path (reloaded at
| 0x400a3cd0.. for the next track, scratch across the end call).
sj_step_a:
        moveal  %a1,%a0
        bsr.s   sj_step
        tstl    %d0
        bne.s   1f
        jmp     A_NOWRAP
1:      subql   #1,%d0
        bne.s   2f
        jmp     A_WRAP
2:      jmp     A_WRAPPED

| ---- 0x400a3ea8: MIDI. a2 = &step[d3], d3 = 8..15 ---------------------------
sj_step_m:
        moveal  %a2,%a0
        bsr.s   sj_step
        tstl    %d0
        bne.s   1f
        jmp     M_NOWRAP
1:      subql   #1,%d0
        bne.s   2f
        jmp     M_WRAP
2:      jmp     M_WRAPPED

| One step of track d3. In: d0 = its length (byte), d1 = the step stock
| stored (byte), a0 = the step byte. Out: d0 = 0 no wrap, 1 the track ends
| and stock clears the step, 2 the track ends and the step is ours.
| Clobbers d1, a1.
sj_step:
        mvzb    %d1,%d1                 | displaced
        mvsb    %d0,%d0                 | displaced
        lea     sj_len,%a1
        moveb   %d0,(%a1,%d3.l)         | for sj_now
        tstw    sj_held
        bne.s   2f
        tstl    sj_disp
        bne.s   2f
        cmpl    %d1,%d0                 | displaced: nothing held, nothing moved
        bgt.s   1f
        moveq   #1,%d0
        rts
1:      moveq   #0,%d0
        rts
2:      lea     -12(%sp),%sp
        movem.l %d2/%d4-%d5,(%sp)
        lea     sj_last,%a1
        addal   %d3,%a1
        movel   sj_disp,%d4
        btst    %d3,%d4
        beq.s   3f
        movel   sj_played,%d2           | stock just made our step the playing one
        bset    %d3,%d2
        movel   %d2,sj_played
        moveq   #0,%d2
        moveb   (%a1),%d2
        addql   #1,%d2
        cmpl    %d1,%d2
        bne.s   3f                      | not ours + 1: someone set the position
        moveq   #0,%d1
        moveb   T_TRUE(%a1),%d1
        addql   #1,%d1                  | the true next step
3:      bsr.s   sj_pick                 | d2 = the step to play, or -1
        tstl    %d2
        bmi.s   5f
        moveb   %d2,(%a0)
        moveb   %d2,(%a1)
        bset    %d3,%d4
        movel   %d4,sj_disp
        cmpl    %d1,%d0
        bgt.s   4f
        clrb    T_TRUE(%a1)             | the pattern's end: the truth wraps
        moveq   #2,%d0
        bra.s   9f
4:      moveb   %d1,T_TRUE(%a1)
        moveq   #0,%d0
        bra.s   9f
5:      btst    %d3,%d4
        beq.s   6f
        bclr    %d3,%d4                 | deselected: back to the true position
        movel   %d4,sj_disp
        moveb   %d1,(%a0)
        movel   sj_played,%d2
        bclr    %d3,%d2
        movel   %d2,sj_played
6:      cmpl    %d1,%d0
        bgt.s   7f
        moveq   #1,%d0
        bra.s   9f
7:      moveq   #0,%d0
9:      movem.l (%sp),%d2/%d4-%d5
        lea     12(%sp),%sp
        rts

| d2 := the step track d3 plays now, or -1 (nothing held, the track not
| selected, no length). Held keys are taken in turn, the next above the one
| this track played last; the key's step is on the page shown when it was
| pressed, folded into the track's length d0. a1 = &sj_last[d3]. Clobbers d5.
sj_pick:
        mvzw    sj_held,%d5
        beq.s   8f
        movel   sj_tracks,%d2
        btst    %d3,%d2
        beq.s   8f
        tstl    %d0
        ble.s   8f
        moveq   #0,%d2
        moveb   T_IDX(%a1),%d2
1:      addql   #1,%d2
        andil   #15,%d2
        btst    %d2,%d5
        beq.s   1b
        moveb   %d2,T_IDX(%a1)
        addl    sj_base,%d2
2:      cmpl    %d0,%d2
        blt.s   9f
        subl    %d0,%d2
        bra.s   2b
8:      moveq   #-1,%d2
9:      rts

| ---- CUE held + PAGE: the mode switch. 4(sp) = code, 8(sp) = event ---------
| Press only: the record's release and repeat are 0, so stock's PAGE handler
| sees neither edge.
sj_toggle:
        clrw    sj_held
        bsr.w   sj_restore
        tstl    sj_mode
        bne.s   1f
        moveq   #1,%d0
        movel   %d0,sj_mode
        pea     SJ_LAYER
        jsr     LPUSH
        addql   #4,%sp
        lea     T_ON,%a0
        bra.s   sj_toast
1:      clrl    sj_mode
        pea     SJ_LAYER
        jsr     LPOP
        addql   #4,%sp
        lea     T_OFF,%a0
sj_toast:
        pea     0x30
        movel   %a0,-(%sp)
        jsr     TOAST
        addql   #8,%sp
        rts

| ---- a trig key while the mode is on. 4(sp) = code 0..15, 8(sp) = event
| (1 press, 0 release, 2 repeat) --------------------------------------------
sj_key:
        movel   4(%sp),%d1
        andil   #15,%d1
        movel   8(%sp),%d0
        beq.s   3f
        subql   #1,%d0
        bne.s   4f                      | repeat
        moveb   KEYROWS+5,%d0           | row 5: bit 5 FUNC, bit 2 CUE
        btst    #5,%d0
        bne.w   5f
        btst    #2,%d0
        bne.w   sj_pickrel
        movel   STEPPAGE,%d0
        andil   #48,%d0
        movel   %d0,sj_base
        mvzw    sj_held,%d0
        bne.s   2f
        movel   #0x0f0f0f0f,%d0         | the first key: every track starts at the lowest
        lea     sj_idx,%a0
        movel   %d0,(%a0)+
        movel   %d0,(%a0)+
        movel   %d0,(%a0)+
        movel   %d0,(%a0)
        moveq   #0,%d0
        bset    %d1,%d0
        movew   %d0,sj_held
        tstl    TRANSPORT
        beq.s   9f
        bra.w   sj_now                  | the first key: at the next step, not the one after
2:      bset    %d1,%d0
        movew   %d0,sj_held
        bra.s   4f
3:      mvzw    sj_held,%d0
        bclr    %d1,%d0
        tstl    %d0                     | (bclr's Z is the bit as it was)
        beq.w   sj_release              | the last key up: now, not a step later
        movew   %d0,sj_held
4:      tstl    TRANSPORT
        bne.s   9f
        bra.w   sj_restore              | stopped: the next start sets every step
9:      rts
| FUNC + trig n: track n in or out of the selection.
5:      movel   sj_tracks,%d0
        bchg    %d1,%d0
        movel   %d0,sj_tracks
        lea     T_TRK,%a0
        moveb   #'T',T_TRK_K-T_TRK(%a0)
        btst    #3,%d1
        beq.s   6f
        moveb   #'M',T_TRK_K-T_TRK(%a0)
6:      btst    %d1,%d0
        sne     %d0                     | selected: 0xff
        andil   #7,%d1
        addil   #'1',%d1
        moveb   %d1,T_TRK_N-T_TRK(%a0)
        moveb   #'N',T_TRK_O-T_TRK(%a0)
        moveb   #' ',T_TRK_O+1-T_TRK(%a0)
        tstb    %d0
        bne.s   7f
        moveb   #'F',T_TRK_O-T_TRK(%a0)
        moveb   #'F',T_TRK_O+1-T_TRK(%a0)
7:      bra.w   sj_toast

| CUE + trig 1 / 2 / 3: what the last key up does. d1 = the key.
sj_pickrel:
        cmpil   #2,%d1
        bhi.s   1f
        movel   %d1,sj_rel
        lea     T_RELS,%a0
        moveal  (%a0,%d1.l*4),%a0
        bra.w   sj_toast
1:      rts

| The last key is up. sj_rel says where each moved track goes:
|   0  where it would have been (the shadow)
|   1  on from the step it is playing: the step after it; a track that has
|      not played a step of ours yet keeps the one waiting
|   2  the pattern's first step
| The tick must not see the keys gone before the steps are set, so both
| happen with it kept out. Clobbers d0, d1, a0, a1.
sj_release:
        movew   %sr,%d1
        movew   #0x2700,%sr
        clrw    sj_held
        movel   sj_disp,%d0
        beq.s   9f
        lea     -16(%sp),%sp
        movem.l %d2-%d5,(%sp)
        movel   sj_rel,%d4
        lea     STEP,%a0
        lea     sj_last,%a1
        moveq   #0,%d2
1:      btst    %d2,%d0
        beq.s   6f
        mvzb    T_TRUE(%a1),%d3
        tstl    %d4
        beq.s   5f
        moveq   #0,%d3
        cmpil   #1,%d4
        bne.s   5f
        movel   sj_played,%d5
        btst    %d2,%d5
        beq.s   6f                      | its first step of ours is still to come
        mvzb    16(%a0),%d3             | the step playing
        addql   #1,%d3
        mvsb    T_LEN(%a1),%d5
        cmpl    %d5,%d3
        blt.s   5f
        moveq   #0,%d3
5:      moveb   %d3,(%a0)
6:      addql   #1,%a0
        addql   #1,%a1
        addql   #1,%d2
        cmpil   #16,%d2
        bne.s   1b
        movem.l (%sp),%d2-%d5
        lea     16(%sp),%sp
        clrl    sj_disp
        clrl    sj_played
9:      movew   %d1,%sr
        rts

| The first key went down while the sequencer runs: every selected track
| that is not moved yet takes the key's step as its next step now, so it
| plays at the next step boundary; left to the tick it would be the one
| after. d1 = the key. The length is the one the tick last compared with
| (none yet: the tick moves the track). Clobbers d0, d1, a0, a1.
sj_now:
        lea     -20(%sp),%sp
        movem.l %d2-%d6,(%sp)
        movel   %d1,%d5
        movel   sj_base,%d3
        addl    %d1,%d3                 | the key's step
        movew   %sr,%d6
        movew   #0x2700,%sr
        movel   sj_tracks,%d4
        lea     STEP,%a0
        lea     sj_last,%a1
        moveq   #0,%d2
1:      btst    %d2,%d4
        beq.s   4f
        movel   sj_disp,%d0
        btst    %d2,%d0
        bne.s   4f
        mvsb    T_LEN(%a1),%d1
        ble.s   4f
        bset    %d2,%d0
        movel   %d0,sj_disp
        moveb   (%a0),T_TRUE(%a1)       | the step it would play next
        movel   %d3,%d0
2:      cmpl    %d1,%d0
        blt.s   3f
        subl    %d1,%d0
        bra.s   2b
3:      moveb   %d0,(%a0)
        moveb   %d0,(%a1)
        moveb   %d5,T_IDX(%a1)
4:      addql   #1,%a0
        addql   #1,%a1
        addql   #1,%d2
        cmpil   #16,%d2
        bne.s   1b
        movew   %d6,%sr
        movem.l (%sp),%d2-%d6
        lea     20(%sp),%sp
        rts

| Every moved track back to its true position, now. The tick writes the same
| bytes, so it is kept out for the sixteen stores. Clobbers d0, d1, a0, a1.
sj_restore:
        movew   %sr,%d1
        movew   #0x2700,%sr
        movel   sj_disp,%d0
        beq.s   3f
        lea     STEP,%a0
        lea     sj_true,%a1
        movel   %d2,-(%sp)
        moveq   #0,%d2
1:      btst    %d2,%d0
        beq.s   2f
        moveb   (%a1),(%a0)
2:      addql   #1,%a0
        addql   #1,%a1
        addql   #1,%d2
        cmpil   #16,%d2
        bne.s   1b
        movel   (%sp)+,%d2
        clrl    sj_disp
        clrl    sj_played
3:      movew   %d1,%sr
        rts

| ---- the CUE held layer's key rows (26 bytes each) ---------------------------
| {code, 0, press, release, repeat, sub-map, flags, delay, rate}. The first
| twelve are stock's rows at 0x400bf122 (track keys, YES, REC1, REC2, TEMPO),
| then PAGE, then the end.
        .balign 2
SJ_CUE_KEYS:
        .irp    k, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17
        .byte   \k, 0
        .long   0x40083dc4, 0, 0, 0, 0
        .word   0, 0
        .endr
        .byte   0x31, 0
        .long   0x400402ec, 0x400402ec, 0, 0, 0
        .word   0, 0
        .byte   0x2b, 0
        .long   0x4003234c, 0, 0, 0, 0
        .word   0, 0
        .byte   0x2c, 0
        .long   0x4003234c, 0, 0, 0, 0
        .word   0, 0
        .byte   0x18, 0
        .long   0x40062d58, 0, 0, 0, 0
        .word   0, 0
        .byte   0x1b, 0
        .long   sj_toggle, 0, 0, 0, 0
        .word   0, 0
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .word   0, 0

| The mode's keys: the sixteen trig keys, press, release and repeat.
SJ_KEYS:
        .irp    k, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
        .byte   \k, 0
        .long   sj_key, sj_key, sj_key, 0, 0
        .word   6, 3
        .endr
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .word   0, 0

T_ON:   .asciz  "STEP JUMP ON"
T_OFF:  .asciz  "STEP JUMP OFF"
T_REL0: .asciz  "RELEASE: IN TIME"
T_REL1: .asciz  "RELEASE: CARRY ON"
T_REL2: .asciz  "RELEASE: STEP 1"
        .balign 4
T_RELS: .long   T_REL0, T_REL1, T_REL2

        .data
        .balign 4
sj_mode:   .long  0                     | 1: the trig keys are ours
sj_tracks: .long  0xffff                | bit t: track t follows a held key
sj_disp:   .long  0                     | bit t: track t's step is ours
sj_base:   .long  0                     | the page of the last press
sj_rel:    .long  0                     | the last key up: 0 in time, 1 carry on, 2 step 1
sj_played: .long  0                     | bit t: track t has played a step of ours
sj_held:   .word  0                     | bit k: trig k + 1 is held
           .word  0
sj_last:   .fill  16, 1, 0              | the step we stored
sj_true:   .fill  16, 1, 0              | the step the track would be on next
sj_idx:    .fill  16, 1, 0              | the key this track played last
sj_len:    .fill  16, 1, 0              | the length the tick last compared with
| An input layer as the stock ones: {0, keys, encoders, 0, 0, -1, -1}; no
| encoder table, as stock's PAGE held layer (0x400beef0).
SJ_LAYER:  .long  0, SJ_KEYS, 0, 0, 0, -1, -1
T_TRK:     .ascii "JUMP "
T_TRK_K:   .ascii "T"
T_TRK_N:   .ascii "1 O"
T_TRK_O:   .asciz "N "
