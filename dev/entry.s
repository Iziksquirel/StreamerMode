# Start of the block: where each part is. Then the places in the middle of the game's code, which keep its registers.
.intel_syntax noprefix
.section .entry,"ax"
.long draw_text, frame, window, log, bubble, small, T, 0
.set CHAT, 0x04
# 0x1406A10D0, called first for everything on the screen. rcx = menu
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
# 0x1406E0703, the chat window. r12 = menu. Hidden unless the player is typing
window:
    mov rax, [rip+T]
    cmp dword ptr [rax+CHAT], 0
    je 1f
    cmp qword ptr [r12+0x17E0], -1
    jne 1f
    jmp [rip+T+0x20]
1:  cmp byte ptr [r12+0x5346], 0
    jmp [rip+T+0x18]
# 0x1406E3719, how many lines the chat log has. r8 = menu, rax is in use
log:
    mov rcx, [rip+T]
    cmp dword ptr [rcx+CHAT], 0
    mov rcx, [r8+0x6F0]
    je 1f
    xor ecx, ecx
1:  jmp [rip+T+0x28]
# 0x1406C4371, a new speech bubble. rsi = menu
bubble:
    mov rcx, [rip+T]
    cmp dword ptr [rcx+CHAT], 0
    lea rcx, [rsi+0x1680]
    je 1f
    jmp [rip+T+0x38]
1:  jmp [rip+T+0x30]
# 0x1407922B3, a text in the small font of the chat box, before its first letter. rcx = text, r15 = length, rdx is in use, r14 = its end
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
.section .table,"a"
.globl T
.hidden T
.balign 8
T: .fill 9, 8, 0
