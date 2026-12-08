#include "save_mem.h"
#if CHAINPAD_SAVE_MEM
#include "serial_output.h"
#include <esp_heap_caps.h>
#ifdef CHAINPAD_BUDGET_BYTES
#include <esp_memory_utils.h>
#include <esp_system.h>
#if !defined(CONFIG_IDF_TARGET_ESP32C6) || CHAINPAD_SAVE_RESERVE
#error "C6 budget experiment requires an isolated C6 build"
#endif
#if CHAINPAD_BUDGET_BYTES > 0
alignas(4) static volatile uint8_t functionChainReserve[CHAINPAD_BUDGET_BYTES];
#endif
#endif
#if CHAINPAD_SAVE_RESERVE
#include <esp_memory_utils.h>
// An ordinary BSS object just like Engine; no early heap allocation.
alignas(4) static volatile uint8_t callChainReserve[7936];
#endif

namespace chimera::savemem {
namespace {
// All access is on loopTask. Preserve both minima even if from different records.
struct Row { uint32_t free, largest; uint16_t hits; uint8_t freeId, largestId; };
Row rows[Count]{};
#ifdef CHAINPAD_BUDGET_BYTES
struct BudgetRow {
  uint32_t internalMinimum, dmaFree, dmaMinimum, dmaLargest;
  uint8_t dmaFreeId, dmaLargestId;
};
BudgetRow extra[Count]{};
#endif
bool armed = false;
constexpr const char* names[] = {"stage-decoded","stage-encoded","file-written","rotation-encoded",
                                 "validate-chain","apply-chain","validate-rotation","apply-rotation"
#ifdef CHAINPAD_BUDGET_BYTES
                                 ,"get-entry","get-preflight","get-encoded","get-sent","get-exit"
#endif
};
}
#ifdef CHAINPAD_BUDGET_BYTES
void beginBudget() {
#if CHAINPAD_BUDGET_BYTES > 0
  functionChainReserve[0] = 0xa5;
  functionChainReserve[sizeof(functionChainReserve)-1] = 0x5a;
#endif
}
#endif
void arm() {
  for (auto& row : rows) row = {};
  armed = true;
}
void sample(Point point, unsigned id) {
  if (!armed) return;
  multi_heap_info_t h{};
  heap_caps_get_info(&h, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
  auto& r = rows[point];
#ifdef CHAINPAD_BUDGET_BYTES
  multi_heap_info_t dma{};
  heap_caps_get_info(&dma, MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA | MALLOC_CAP_8BIT);
  auto& b = extra[point];
  if (!r.hits || dma.total_free_bytes < b.dmaFree) { b.dmaFree = dma.total_free_bytes; b.dmaFreeId = id; }
  if (!r.hits || dma.largest_free_block < b.dmaLargest) { b.dmaLargest = dma.largest_free_block; b.dmaLargestId = id; }
  b.dmaMinimum = dma.minimum_free_bytes;
  b.internalMinimum = h.minimum_free_bytes;
#endif
  if (!r.hits || h.total_free_bytes < r.free) { r.free = h.total_free_bytes; r.freeId = id; }
  if (!r.hits || h.largest_free_block < r.largest) { r.largest = h.largest_free_block; r.largestId = id; }
  if (r.hits != UINT16_MAX) ++r.hits;
}
void print(Print& out) {
  armed = false;
#ifdef CHAINPAD_BUDGET_BYTES
  outputPrintf(out, "C6 BUDGET bytes=%u resetReason=%d", unsigned(CHAINPAD_BUDGET_BYTES), int(esp_reset_reason()));
#if CHAINPAD_BUDGET_BYTES > 0
  auto* first = const_cast<const uint8_t*>(functionChainReserve);
  auto* last = first + sizeof(functionChainReserve)-1;
  outputPrintf(out, " first=%p last=%p internal=%u dma=%u retained=%u", first, last,
    unsigned(esp_ptr_internal(first) && esp_ptr_internal(last)), unsigned(esp_ptr_dma_capable(first) && esp_ptr_dma_capable(last)),
    unsigned(functionChainReserve[0] == 0xa5 && functionChainReserve[sizeof(functionChainReserve)-1] == 0x5a));
#endif
  out.println();
  multi_heap_info_t dma{};
  heap_caps_get_info(&dma, MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA | MALLOC_CAP_8BIT);
  outputPrintf(out,"DMA boundary free=%u minFree=%u largest=%u\n",unsigned(dma.total_free_bytes),
    unsigned(dma.minimum_free_bytes),unsigned(dma.largest_free_block));
#endif
#if CHAINPAD_SAVE_RESERVE
  outputPrintf(out, "RESERVE bytes=%u internal=%u\n", unsigned(sizeof(callChainReserve)),
               unsigned(esp_ptr_internal(const_cast<const uint8_t*>(callChainReserve))));
#endif
  for (unsigned i = 0; i < Count; ++i) {
    const auto& r = rows[i];
    outputPrintf(out, "SAVE %s n=%u free=%lu id=%u largest=%lu id=%u\n",
                 names[i], unsigned(r.hits), (unsigned long)r.free, unsigned(r.freeId),
                 (unsigned long)r.largest, unsigned(r.largestId));
#ifdef CHAINPAD_BUDGET_BYTES
    if (r.hits) {
      const auto& b = extra[i];
      outputPrintf(out, "BUDGET %s intLow=%u dmaLow=%u dmaFree=%u id=%u dmaLargest=%u id=%u\n",
        names[i], unsigned(b.internalMinimum), unsigned(b.dmaMinimum), unsigned(b.dmaFree), unsigned(b.dmaFreeId),
        unsigned(b.dmaLargest), unsigned(b.dmaLargestId));
    }
#endif
  }
}
}
#endif
