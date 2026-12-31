# Start of the block: where each part is. Then the places in the middle of the game's code, which keep its registers.
.intel_syntax noprefix
.section .entry,"ax"
.long draw_text, frame, window, log, bubble, small, next, count, skip, skip2, arrive, wake, T, 0, 0, 0
.set CHAT, 0x04                         # 0 shown, 1 hidden, 2 only party chat
# A message in the chat log: what it is at +46h (4 = a notice of the game, only on the Notice tab), its channel at +35h (1 = party)
.macro goon_if_shown entry, to
    cmp byte ptr [\entry+0x46], 4
    je \to
    cmp byte ptr [\entry+0x35], 1
    je \to
.endm
# 0x1406B4660, called first for everything on the screen. rcx = menu
frame:
    push rcx
    push rdx
    push r8
    push r9
    sub rsp, 0x28
    call collect
    add rsp, 0x28
    pop r9
    pop r8
    pop rdx
    pop rcx
    push rbp
    push r15
    push r14
    jmp [rip+T+0x10]
# 0x1406F2B78, the chat window. rsi = menu, not drawn if xmm6 (how far it is faded in) is 0. Hidden unless the player is typing
window:
    ucomiss xmm0, xmm6
    jae 2f
    push rax
    mov rax, [rip+T]
    cmp dword ptr [rax+CHAT], 1
    pop rax
    jne 1f
    cmp qword ptr [rsi+0x17E0], -1
    jne 1f
2:  jmp [rip+T+0x20]
1:  jmp [rip+T+0x18]
# 0x1406F5B9B, how many lines the chat log has: rcx. rdx = menu, rax is in use, r8 is free
log:
    mov r8, [rip+T]
    cmp dword ptr [r8+CHAT], 1
    je 1f
    test rcx, rcx
    je 1f
    jmp [rip+T+0x28]
1:  jmp [rip+T+0x88]
# 0x1406D85AA, a new speech bubble, its text is ready. r14 = the message, with its channel at +A0h
bubble:
    mov rcx, [rip+T]
    cmp dword ptr [rcx+CHAT], 1
    jb 1f
    je 2f
    cmp byte ptr [r14+0xA0], 1
    je 1f
2:  jmp [rip+T+0x38]
1:  cmp dword ptr [rbp+0x6E0], 1
    jmp [rip+T+0x30]
# 0x1407E9A03, a text in the small font of the chat box, before its first letter. rcx = text, r15 = length, rdx is in use, r14 = its end
small:
    push rdx
    sub rsp, 0x28
    mov rdx, r15
    lea r8, [rsp+0x20]
    call small_text
    mov r15, [rsp+0x20]
    add rsp, 0x28
    pop rdx
    mov rcx, rax
    mov rdi, rax
    lea r14, [rax+r15]
    mov [rbp+0x110], rcx
    mov [rbp+0x118], r15
    xor r8d, r8d
    jmp [rip+T+0x40]
# 0x1407914A0, the next message to show, of those from rcx on. Returns it in rdx (0 = no more) and its number in rax. Asked again until
# it is one that may be shown.
next:
    mov rax, [rip+T]
    cmp dword ptr [rax+CHAT], 2
    jne game_next
1:  push rcx
    push rdx
    push r8
    sub rsp, 0x20
    call game_next
    add rsp, 0x20
    pop r8
    pop r10
    pop rcx
    test rdx, rdx
    je 2f
    goon_if_shown rdx, 2f
    mov rdx, r10
    jmp 1b
2:  ret
game_next:
    push r14
    push rsi
    push rdi
    push rbx
    jmp [rip+T+0x48]
# Three functions that count the lines of one message, or step over them. For one that is not shown they get an empty one instead,
# which the game leaves out itself: a notice, or on the Notice tab a message of area chat.
.macro leave_out entry, to
    mov rax, [rip+T]
    cmp dword ptr [rax+CHAT], 2
    jne \to
    goon_if_shown \entry, \to
    mov rax, [rcx]
    mov rax, [rax]
.endm
.macro empty entry
    cmp byte ptr [rax+0xF1], 4          # the tab
    lea \entry, [rip+a_notice]
    lea rax, [rip+a_message]
    cmove \entry, rax
.endm
# 0x1407B4EC0, r8 = the message
count:
    leave_out r8, 1f
    empty r8
1:  push r15
    push r14
    push rsi
    jmp [rip+T+0x50]
# 0x1407B5010, r8 = the message
skip:
    leave_out r8, 1f
    mov rax, [rax]
    empty r8
1:  push r15
    push r14
    push r13
    jmp [rip+T+0x58]
# 0x1407B51E0, rdx = the message
skip2:
    leave_out rdx, 1f
    mov rax, [rax]
    empty rdx
1:  push r15
    push r14
    push r13
    jmp [rip+T+0x60]
# 0x140796D9B, a message has arrived and what is on the screen keeps its place. rdx = the message in the log, rsi = the chat,
# al = the message's mark for muted ones
arrive:
    push rcx
    mov rcx, [rip+T]
    cmp dword ptr [rcx+CHAT], 2
    pop rcx
    jne 1f
    goon_if_shown rdx, 1f
    jmp [rip+T+0x70]
1:  test byte ptr [rsi+0xF0], al
    jmp [rip+T+0x68]
# 0x140797C32, a message has arrived and the chat box fades in. rdi = its channel
wake:
    mov rax, [rip+T]
    cmp dword ptr [rax+CHAT], 2
    movzx eax, byte ptr [rdi]
    movzx edx, al
    jne 1f
    cmp edx, 1
    je 1f
    jmp [rip+T+0x80]
1:  jmp [rip+T+0x78]
a_notice: .fill 0x46, 1, 0
    .byte 4, 0
a_message: .fill 0x48, 1, 0
.section .table,"a"
.globl T
.hidden T
.balign 8
T: .fill 18, 8, 0
