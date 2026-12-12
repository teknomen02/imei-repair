import unittest

from old_gsm_tools.imei_service import (
    compare_imei,
    identify_chipset,
    mask_imei,
    read_accessible_imeis,
)


class ImeiServiceTests(unittest.TestCase):
    def test_reads_dual_sim_from_fixed_properties(self):
        properties = {
            "persist.radio.imei1": "490154203237518",
            "persist.radio.imei2": "490154203237500",
        }
        result = read_accessible_imeis(lambda name: properties.get(name, ""))
        self.assertEqual(set(result), {"IMEI 1", "IMEI 2"})
        self.assertTrue(result["IMEI 1"].valid)
        self.assertEqual(result["IMEI 2"].property_name, "persist.radio.imei2")

    def test_skips_unavailable_properties_and_reports_invalid_value(self):
        result = read_accessible_imeis(
            lambda name: "123" if name == "ril.imei" else ""
        )
        self.assertIn("IMEI 1", result)
        self.assertFalse(result["IMEI 1"].valid)

    def test_identifies_chipset_families(self):
        self.assertEqual(identify_chipset("mt6877"), "MediaTek")
        self.assertEqual(identify_chipset("qcom"), "Qualcomm")
        self.assertEqual(identify_chipset("ums512"), "Unisoc")
        self.assertEqual(identify_chipset("unknown"), "Bilinmiyor")

    def test_masks_and_compares_without_modifying_values(self):
        value = "490154203237518"
        self.assertEqual(mask_imei(value), "•••••••••••7518")
        self.assertTrue(compare_imei(value, value))
        self.assertFalse(compare_imei(value, "123"))


if __name__ == "__main__":
    unittest.main()
