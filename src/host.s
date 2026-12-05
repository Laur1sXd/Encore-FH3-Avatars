/* Encore 2.1.6 Windows x64 bridge. The build tool resolves the five
   external relative offsets against the pinned Encore image. */
.intel_syntax noprefix
.text
.globl avatar_host_start
avatar_host_start:
    pushfq
    push rax
    push rcx
    push rdx
    push r8
    push r9
    push r10
    push r11
    push rbx
    sub rsp, 0x440             /* aligned call stack, 32-byte shadow space */
    lea rbx, [rsp + 0x20]
    xor ecx, ecx
    mov rdx, rbx
    mov r8d, 480              /* room for the plugin filename after the slash */
    .byte 0xff, 0x15         /* call [rip + GetModuleFileNameW thunk] */
    .long 0x60606001
    test eax, eax
    jz start_done
    cmp eax, 480
    jae start_done

find_directory:
    test eax, eax
    jz start_done
    cmp word ptr [rbx + 2 * rax - 2], 92
    je directory_found
    dec eax
    jmp find_directory

directory_found:
    lea rdx, [rbx + 2 * rax]
    lea rcx, [rip + dll_name]
copy_filename:
    mov ax, word ptr [rcx]
    mov word ptr [rdx], ax
    add rcx, 2
    add rdx, 2
    test ax, ax
    jnz copy_filename

    mov rcx, rbx
    xor edx, edx
    mov r8d, 0x900           /* DLL directory and System32 */
    .byte 0xff, 0x15         /* call [rip + LoadLibraryExW thunk] */
    .long 0x60606002
    test rax, rax
    jz start_done
    mov rbx, rax
    mov rcx, rax
    lea rdx, [rip + init_name]
    .byte 0xff, 0x15         /* call [rip + GetProcAddress thunk] */
    .long 0x60606003
    test rax, rax
    jz start_done
    mov rcx, rbx
    call rax
    .byte 0x48, 0x89, 0x05  /* mov [rip + active catalog pointer], rax */
    .long 0x60606004

start_done:
    add rsp, 0x440
    pop rbx
    pop r11
    pop r10
    pop r9
    pop r8
    pop rdx
    pop rcx
    pop rax
    popfq
    .byte 0xe9               /* jmp original entry point */
    .long 0x60606005

.globl avatar_host_picker
avatar_host_picker:
    .ascii "PICKMARK"
    lea rbx, [rsi + 0x790]    /* replay overwritten Encore instruction */
    pushfq
    push rax
    push rcx
    push rdx
    push r8
    push r9
    push r10
    push r11
    .byte 0x4c, 0x8b, 0x15  /* mov r10, [rip + active catalog pointer] */
    .long 0x60606006
    test r10, r10
    jz picker_done
    mov r11, qword ptr [rsp + 0x78]  /* stock Vec address */
    test r11, r11
    jz picker_done
    cmp qword ptr [rsp + 0x80], 14    /* stock Vec length */
    jb picker_done

    xor r9d, r9d
pick_one:
    cmp qword ptr [r11 + 16], 1000
    jne pick_next
    mov rdx, qword ptr [r11 + 8]
    test rdx, rdx
    jz pick_next
    mov rcx, r10
    mov r8d, 125
copy_record:
    mov rax, qword ptr [rcx]
    mov qword ptr [rdx], rax
    add rcx, 8
    add rdx, 8
    dec r8d
    jnz copy_record
pick_next:
    add r11, 24
    add r10, 1000
    inc r9d
    cmp r9d, 14
    jb pick_one

picker_done:
    pop r11
    pop r10
    pop r9
    pop r8
    pop rdx
    pop rcx
    pop rax
    popfq
    ret

dll_name:
    .short 69,110,99,111,114,101,70,72,51,65,118,97,116,97,114,115,46,100,108,108,0
init_name:
    .asciz "EncoreAvatarCatalogInitV1"
