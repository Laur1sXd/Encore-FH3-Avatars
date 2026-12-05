/* Self-contained FH3 catalog DLL. The only files it writes are a versioned
   cache of the embedded pack, which Encore's avatar editor reads normally. */
typedef __WCHAR_TYPE__ wchar_t;
typedef __SIZE_TYPE__ size_t;
typedef unsigned long DWORD;
typedef unsigned char BYTE;
typedef void *HANDLE;

typedef struct {
    DWORD attributes;
    DWORD timestamps[6];
    DWORD size_high, size_low;
} FileInfo;

__declspec(dllimport) DWORD GetEnvironmentVariableW(const wchar_t *, wchar_t *, DWORD);
__declspec(dllimport) int SetEnvironmentVariableW(const wchar_t *, const wchar_t *);
__declspec(dllimport) int CreateDirectoryW(const wchar_t *, void *);
__declspec(dllimport) DWORD GetFileAttributesW(const wchar_t *);
__declspec(dllimport) int GetFileAttributesExW(const wchar_t *, int, FileInfo *);
__declspec(dllimport) HANDLE CreateFileW(const wchar_t *, DWORD, DWORD, void *, DWORD, DWORD, HANDLE);
__declspec(dllimport) int WriteFile(HANDLE, const void *, DWORD, DWORD *, void *);
__declspec(dllimport) int MoveFileExW(const wchar_t *, const wchar_t *, DWORD);
__declspec(dllimport) int CloseHandle(HANDLE);
__declspec(dllimport) HANDLE CreateMutexW(void *, int, const wchar_t *);
__declspec(dllimport) DWORD WaitForSingleObject(HANDLE, DWORD);
__declspec(dllimport) int ReleaseMutex(HANDLE);
__declspec(dllimport) void *VirtualAlloc(void *, size_t, DWORD, DWORD);
__declspec(dllimport) int VirtualFree(void *, size_t, DWORD);
__declspec(dllimport) int CreateDecompressor(DWORD, void *, HANDLE *);
__declspec(dllimport) int Decompress(HANDLE, const void *, size_t, void *, size_t, size_t *);
__declspec(dllimport) int CloseDecompressor(HANDLE);

#define NULL ((void *)0)
#define INVALID_HANDLE ((HANDLE)-1)
#define INVALID_ATTRIBUTES ((DWORD)-1)
#define DIRECTORY 0x10
#define PATH_CAPACITY 512
#define CHUNK_SIZE (1024ul * 1024ul)

static const BYTE catalog[] = {
#include "catalog.inc"
};
_Static_assert(sizeof catalog == 14000, "Unexpected avatar catalog size");
#include "cache-key.h"
extern const BYTE avatar_payload[];

static int append(wchar_t *path, DWORD used, const wchar_t *part) {
    while (*part && used + 1 < PATH_CAPACITY) path[used++] = *part++;
    path[used] = L'\0';
    return *part ? 0 : (int)used;
}

static int directory(const wchar_t *path) {
    if (CreateDirectoryW(path, NULL)) return 1;
    DWORD attributes = GetFileAttributesW(path);
    return attributes != INVALID_ATTRIBUTES && (attributes & DIRECTORY);
}

static DWORD read_u32(const BYTE **p) {
    const BYTE *in = *p;
    *p += 4;
    return in[0] | ((DWORD)in[1] << 8) | ((DWORD)in[2] << 16) | ((DWORD)in[3] << 24);
}

static DWORD aligned(DWORD n) { return (n + 3u) & ~3u; }

static int matches(const wchar_t *path, DWORD length) {
    FileInfo file;
    return GetFileAttributesExW(path, 0, &file) && !(file.attributes & DIRECTORY)
        && !file.size_high && file.size_low == length;
}

static int parents(wchar_t *path, int root) {
    for (int i = root + 1; path[i]; i++) {
        if (path[i] != L'\\') continue;
        path[i] = L'\0';
        int okay = directory(path);
        path[i] = L'\\';
        if (!okay) return 0;
    }
    return 1;
}

static int restore_pack(wchar_t *path, int root) {
    const BYTE *cursor = avatar_payload;
    DWORD count = read_u32(&cursor);
    HANDLE decoder = NULL;
    BYTE *scratch = NULL;
    int okay = 1;
    for (DWORD i = 0; i < count && okay; i++) {
        DWORD name_bytes = read_u32(&cursor), length = read_u32(&cursor), parts = read_u32(&cursor);
        int end = append(path, root, (const wchar_t *)cursor);
        cursor += aligned(name_bytes);
        if (!end) { okay = 0; break; }
        HANDLE file = INVALID_HANDLE;
        int exists = matches(path, length);
        if (!exists) {
            if (!parents(path, root) || !append(path, end, L".new")) { okay = 0; break; }
            file = CreateFileW(path, 0x40000000, 0, NULL, 2, 0x80, NULL);
            if (file == INVALID_HANDLE) { okay = 0; break; }
        }
        for (DWORD chunk = 0; chunk < parts; chunk++) {
            DWORD original = read_u32(&cursor), stored = read_u32(&cursor);
            const BYTE *bytes = cursor;
            cursor += aligned(stored);
            if (exists || !okay) continue;
            if (stored != original) {
                if (!decoder && !CreateDecompressor(4, NULL, &decoder)) { okay = 0; continue; }
                if (!scratch) scratch = VirtualAlloc(NULL, CHUNK_SIZE, 0x3000, 4);
                size_t wrote = 0;
                if (!scratch || !Decompress(decoder, bytes, stored, scratch, CHUNK_SIZE, &wrote) || wrote != original) {
                    okay = 0;
                    continue;
                }
                bytes = scratch;
            }
            DWORD written = 0;
            if (!WriteFile(file, bytes, original, &written, NULL) || written != original) okay = 0;
        }
        if (file != INVALID_HANDLE) {
            if (!CloseHandle(file)) okay = 0;
            path[end] = L'\0';
            if (okay) {
                wchar_t temporary[PATH_CAPACITY];
                if (!append(temporary, 0, path) || !append(temporary, end, L".new")
                    || !MoveFileExW(temporary, path, 1)) okay = 0;
            }
        }
    }
    if (scratch) VirtualFree(scratch, 0, 0x8000);
    if (decoder) CloseDecompressor(decoder);
    path[root] = L'\0';
    return okay;
}

__declspec(dllexport) const BYTE *EncoreAvatarCatalogInitV1(HANDLE module) {
    (void)module;
    wchar_t pack[PATH_CAPACITY];
    wchar_t override[2];
    if (GetEnvironmentVariableW(L"ENCORE_AVATAR_DIR", override, 2)) return NULL;
    DWORD length = GetEnvironmentVariableW(L"LOCALAPPDATA", pack, PATH_CAPACITY);
    if (!length || length >= PATH_CAPACITY) return NULL;
    int root = append(pack, length, L"\\Encore");
    if (!root || !directory(pack)) return NULL;
    root = append(pack, root, L"\\cache");
    if (!root || !directory(pack)) return NULL;
    root = append(pack, root, L"\\" CACHE_FOLDER);
    if (!root) return NULL;

    HANDLE mutex = CreateMutexW(NULL, 0, L"Local\\" CACHE_FOLDER);
    if (!mutex) return NULL;
    DWORD waited = WaitForSingleObject(mutex, 15000);
    int ready = 0;
    if (waited == 0 || waited == 0x80) {
        ready = directory(pack) && restore_pack(pack, root);
        ReleaseMutex(mutex);
    }
    CloseHandle(mutex);
    return ready && SetEnvironmentVariableW(L"ENCORE_AVATAR_DIR", pack) ? catalog : NULL;
}
