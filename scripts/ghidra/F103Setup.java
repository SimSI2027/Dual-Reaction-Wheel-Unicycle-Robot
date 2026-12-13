// Pre-analysis for a raw STM32F103 flash image loaded at 0x08000000 (ARM:LE:32:Cortex):
// adds RAM, peripheral and bit-band blocks, and creates a function for every vector.
// @category STM32
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.symbol.SourceType;

public class F103Setup extends GhidraScript {
    static final String[] CORE = {"initial_sp", "Reset", "NMI", "HardFault", "MemManage",
        "BusFault", "UsageFault", "rsv7", "rsv8", "rsv9", "rsv10", "SVC", "DebugMon", "rsv13",
        "PendSV", "SysTick"};
    static final String[] IRQ = {"WWDG", "PVD", "TAMPER", "RTC", "FLASH", "RCC", "EXTI0",
        "EXTI1", "EXTI2", "EXTI3", "EXTI4", "DMA1_Ch1", "DMA1_Ch2", "DMA1_Ch3", "DMA1_Ch4",
        "DMA1_Ch5", "DMA1_Ch6", "DMA1_Ch7", "ADC1_2", "USB_HP_CAN_TX", "USB_LP_CAN_RX0",
        "CAN_RX1", "CAN_SCE", "EXTI9_5", "TIM1_BRK", "TIM1_UP", "TIM1_TRG_COM", "TIM1_CC",
        "TIM2", "TIM3", "TIM4", "I2C1_EV", "I2C1_ER", "I2C2_EV", "I2C2_ER", "SPI1", "SPI2",
        "USART1", "USART2", "USART3", "EXTI15_10", "RTCAlarm", "USBWakeUp"};

    private void block(Memory mem, String name, long start, long size) {
        try {
            mem.createUninitializedBlock(name, toAddr(start), size, false).setVolatile(
                !name.startsWith("RAM"));
        } catch (Exception e) {
            println("block " + name + ": " + e.getMessage());
        }
    }

    @Override
    public void run() throws Exception {
        Memory mem = currentProgram.getMemory();
        block(mem, "RAM", 0x20000000L, 0x5000);
        block(mem, "RAM_BB", 0x22000000L, 0x100000);
        block(mem, "APB1", 0x40000000L, 0x8000);
        block(mem, "APB2", 0x40010000L, 0x4000);
        block(mem, "AHB", 0x40020000L, 0x4000);
        block(mem, "PERIPH_BB", 0x42000000L, 0x480000);
        block(mem, "SCS", 0xE000E000L, 0x1000);
        Address base = toAddr(0x08000000L);
        for (int i = 1; i < CORE.length + IRQ.length; i++) {
            Address slot = base.add(i * 4L);
            long v = mem.getInt(slot) & 0xffffffffL;
            String name = (i < 16 ? CORE[i] : IRQ[i - 16]) + "_Handler";
            createLabel(slot, "vec_" + name, true, SourceType.USER_DEFINED);
            if ((v & 1) == 0 || v < 0x08000000L || v >= 0x08020000L) continue;
            Address f = toAddr(v & ~1L);
            disassemble(f);
            Function fn = getFunctionAt(f);
            if (fn == null) {
                createFunction(f, name);
            } else if (fn.getName().startsWith("FUN_")) {
                fn.setName(name, SourceType.USER_DEFINED);
            } else {
                createLabel(f, name, false, SourceType.USER_DEFINED);
            }
        }
    }
}
