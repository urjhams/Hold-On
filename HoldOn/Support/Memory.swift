import Darwin
import os

/// phys_footprint is the jetsam metric (KB§9).
enum Memory {
    private static func vmInfo() -> task_vm_info_data_t? {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
        let kr = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
            }
        }
        return kr == KERN_SUCCESS ? info : nil
    }

    static func physFootprintMB() -> Double { Double(vmInfo()?.phys_footprint ?? 0) / 1_048_576 }
    static func peakFootprintMB() -> Double { Double(vmInfo()?.ledger_phys_footprint_peak ?? 0) / 1_048_576 }
    static func availableMB() -> Double { Double(os_proc_available_memory()) / 1_048_576 }
}
