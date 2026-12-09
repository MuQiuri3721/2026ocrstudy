package com.zhiyue.dto;

import java.math.BigDecimal;

public record KpNode(String code, String name, String module, String stage, BigDecimal examWeight) {
}
