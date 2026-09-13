from backend.models.query_plan import QueryPlan

class QueryPlanValidator:
    VALID_TOOLS = {
        "get_order_trends",
        "get_product_category_performance",
        "get_seller_performance",
        "get_customer_review_analysis",
        "get_payment_breakdown",
        "get_delivery_performance",
        "compute_statistical_analysis",
        "get_dataset_metadata"
    }

    VALID_STATES = {
        "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", 
        "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", 
        "SP", "SE", "TO"
    }

    @staticmethod
    def _validate_limit(args: dict, min_val: int = 1, max_val: int = 100):
        if "limit" in args:
            try:
                val = int(args["limit"])
                if not (min_val <= val <= max_val):
                    raise ValueError(f"INVALID_INPUT: limit must be between {min_val} and {max_val}")
            except (TypeError, ValueError):
                raise ValueError(f"INVALID_INPUT: limit must be between {min_val} and {max_val}")

    @staticmethod
    def _validate_dates(args: dict):
        import re
        from datetime import datetime
        
        date_pattern = re.compile(r'^\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2}:\d{2})?$')
        
        for date_key in ("from_date", "to_date"):
            if date_key in args and args[date_key] is not None:
                val = str(args[date_key]).strip()
                if not date_pattern.match(val):
                    raise ValueError(f"INVALID_INPUT: Invalid {date_key} format: '{val}'. Expected YYYY-MM-DD or YYYY-MM-DD HH:MM:SS")
                try:
                    if len(val) == 10:
                        datetime.strptime(val, "%Y-%m-%d")
                    else:
                        datetime.strptime(val, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    raise ValueError(f"INVALID_INPUT: Invalid calendar date for {date_key}: '{val}'")
                    
        if "from_date" in args and "to_date" in args and args["from_date"] and args["to_date"]:
            if args["from_date"] > args["to_date"]:
                raise ValueError("INVALID_INPUT: from_date must be <= to_date")

    @staticmethod
    def _validate_state(args: dict):
        if "state" in args and args["state"] is not None:
            norm_state = str(args["state"]).strip().upper()
            if norm_state not in QueryPlanValidator.VALID_STATES:
                raise ValueError(f"INVALID_INPUT: Invalid state code {args['state']}")
            args["state"] = norm_state

    @staticmethod
    def validate(plan: QueryPlan) -> QueryPlan:
        if plan.tool_name not in QueryPlanValidator.VALID_TOOLS:
            raise ValueError(f"Invalid tool: {plan.tool_name}")
            
        # Filter None values
        plan.arguments = {k: v for k, v in plan.arguments.items() if v is not None}
        args = plan.arguments
        
        # Universal limit validation
        QueryPlanValidator._validate_limit(args, min_val=10 if plan.tool_name == "get_seller_performance" else 1, max_val=100)

        # Validations according to the contracts defined in SPEC.md
        if plan.tool_name == "get_order_trends":
            if "metric" not in args or "group_by" not in args:
                raise ValueError("Missing required arguments for get_order_trends")
            if args["metric"] not in ["revenue", "orders", "both"]:
                raise ValueError("Invalid metric")
            if args["group_by"] not in ["month", "quarter", "year"]:
                raise ValueError("Invalid group_by")
            QueryPlanValidator._validate_dates(args)
            QueryPlanValidator._validate_state(args)
                
        elif plan.tool_name == "get_product_category_performance":
            QueryPlanValidator._validate_limit(args, 1, 100)
                
        elif plan.tool_name == "get_seller_performance":
            QueryPlanValidator._validate_limit(args, 10, 100)
            QueryPlanValidator._validate_state(args)

        elif plan.tool_name == "get_customer_review_analysis":
            QueryPlanValidator._validate_dates(args)
            QueryPlanValidator._validate_state(args)

        elif plan.tool_name == "get_payment_breakdown":
            QueryPlanValidator._validate_dates(args)

        elif plan.tool_name == "get_delivery_performance":
            QueryPlanValidator._validate_state(args)
                
        return plan
